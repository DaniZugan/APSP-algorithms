#include "GraphTools.h"
#include "../utils.h"
#include "../graphGenerators.h"

#include <math.h>
#include <stdio.h>
#ifndef _WIN32
#include <sys/mman.h>
#endif
#include <stdlib.h>
#include <string.h>

#define SNAP_FOLDER "../SNAP-citHepTh" // temporary: only cit-HepTh with a longer limit
#define SNAP_CSV "../results/SNAP_citHepTh_data.csv"

// Graphs with more vertices are skipped. Above ~46000 vertices n*n overflows int in the SCC algorithms (InitAdjList),
// so the limit must stay below that. Memory: the test process keeps only the graph (4*n^2 bytes) and SNAP_CHECK_ROWS
// rows of the reference; a child needs about 8*n^2 more (output + last), Cit-HepTh (n = 27770): ~3.1 GB per matrix.
#define SNAP_MAX_NODES 46000

// Number of rows of the Tree output the other algorithms are checked against. A full n x n reference would need
// another 4*n^2 bytes in the test process, which does not fit for Cit-HepTh on 16 GB.
#define SNAP_CHECK_ROWS 100

// 1: bitcoin graphs (file name contains "bitcoin") use their trust ratings as weights,
// rating -10 -> weight 1, rating 10 -> weight 0, linear in between. 0: random weights as for the other graphs.
#define SNAP_BITCOIN_RATINGS 1

// Pomožne funkcije ----------------------------------------------------------------------------------------------------
static int compareLongs(const void* a, const void* b)
{
    long x = *(const long*)a;
    long y = *(const long*)b;
    return (x > y) - (x < y);
}

// Index of id in the sorted array ids (ids are unique)
static int findId(const long* ids, int n, long id)
{
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        int mid = lo + (hi - lo) / 2;
        if (ids[mid] < id) lo = mid + 1;
        else if (ids[mid] > id) hi = mid - 1;
        else return mid;
    }
    return -1;
}

static int compareStrings(const void* a, const void* b)
{
    return strcmp(*(char* const*)a, *(char* const*)b);
}

// All regular files in folder except hidden ones (.DS_Store, ...), sorted by name
static char** listSnapFiles(const char* folder, int* count)
{
    *count = 0;
    DIR* dir = opendir(folder);
    if (!dir) {
        perror("Failed to open SNAP folder");
        return NULL;
    }

    int capacity = 16;
    char** names = malloc(capacity * sizeof(char*));
    struct dirent* entry;
    while ((entry = readdir(dir)) != NULL) {
        if (entry->d_type != DT_REG || entry->d_name[0] == '.') continue;
        if (*count == capacity) {
            capacity *= 2;
            names = realloc(names, capacity * sizeof(char*));
        }
        names[(*count)++] = strdup(entry->d_name);
    }
    closedir(dir);

    qsort(names, *count, sizeof(char*), compareStrings);
    return names;
}

// Reads one line into *buf (grown as needed), without the trailing newline. Returns 0 at end of file.
static int readLine(FILE* file, char** buf, size_t* capacity)
{
    size_t len = 0;
    int ch;
    while ((ch = fgetc(file)) != EOF && ch != '\n') {
        if (len + 1 >= *capacity) {
            *capacity *= 2;
            *buf = realloc(*buf, *capacity);
        }
        (*buf)[len++] = (char)ch;
    }
    if (ch == EOF && len == 0) return 0;
    if (len > 0 && (*buf)[len - 1] == '\r') len--;
    (*buf)[len] = '\0';
    return 1;
}

// Hash table that gives every user name a number (wiki-RfA uses names instead of ids)
typedef struct {
    char** keys;
    long* ids;
    size_t capacity;
    size_t count;
} NameTable;

static unsigned long hashName(const char* s)
{
    unsigned long h = 5381;
    while (*s) h = h * 33 + (unsigned char)*s++;
    return h;
}

static void nameTableInsert(NameTable* t, char* key, long id)
{
    size_t i = hashName(key) & (t->capacity - 1);
    while (t->keys[i] != NULL) i = (i + 1) & (t->capacity - 1);
    t->keys[i] = key;
    t->ids[i] = id;
}

static long nameId(NameTable* t, const char* name)
{
    size_t i = hashName(name) & (t->capacity - 1);
    while (t->keys[i] != NULL) {
        if (strcmp(t->keys[i], name) == 0) return t->ids[i];
        i = (i + 1) & (t->capacity - 1);
    }

    if (2 * (t->count + 1) > t->capacity) { // keep the table at most half full
        char** oldKeys = t->keys;
        long* oldIds = t->ids;
        size_t oldCapacity = t->capacity;
        t->capacity *= 2;
        t->keys = calloc(t->capacity, sizeof(char*));
        t->ids = malloc(t->capacity * sizeof(long));
        for (size_t j = 0; j < oldCapacity; ++j)
            if (oldKeys[j] != NULL) nameTableInsert(t, oldKeys[j], oldIds[j]);
        free(oldKeys);
        free(oldIds);
    }

    long id = (long)t->count++;
    nameTableInsert(t, strdup(name), id);
    return id;
}

static void freeNameTable(NameTable* t)
{
    for (size_t i = 0; i < t->capacity; ++i)
        free(t->keys[i]);
    free(t->keys);
    free(t->ids);
}

typedef struct {
    long* from;
    long* to;
    float* w; // weight of the edge, negative means a random weight from frand()
    int m;
    int capacity;
} EdgeList;

static void addEdge(EdgeList* e, long a, long b, float w)
{
    if (e->m == e->capacity) {
        e->capacity *= 2;
        e->from = realloc(e->from, e->capacity * sizeof(long));
        e->to = realloc(e->to, e->capacity * sizeof(long));
        e->w = realloc(e->w, e->capacity * sizeof(float));
    }
    e->from[e->m] = a;
    e->to[e->m] = b;
    e->w[e->m] = w;
    e->m++;
}

// Trust rating -10..10 (soc-sign-bitcoin*) -> weight 1..0: distrust is a long edge, full trust a free one
static float ratingWeight(long rating)
{
    if (rating < -10) rating = -10;
    if (rating > 10) rating = 10;
    return (float)(10 - rating) / 20.0f;
}

/*
 * Reads a SNAP graph. Supported formats (decided line by line):
 *   - edge list "from to ..." separated by spaces, tabs or commas, "#" comment lines
 *     (Wiki-Vote, Cit-HepTh, email-Eu-core, soc-sign-bitcoin*.csv; extra columns are ignored)
 *   - wikiElec: "U <id> ..." starts an election, every "V <vote> <id> ..." is an edge voter -> candidate
 *   - wiki-RfA: "SRC:<name>" then "TGT:<name>" is an edge source -> target, names are numbered
 *     (votes with an empty SRC are anonymous and ignored)
 * Node ids are not contiguous (e.g. 1001, 9304045), so they are remapped to 0..n-1 in increasing order.
 * Self loops are ignored and every edge gets a random weight from frand(). With SNAP_BITCOIN_RATINGS the
 * bitcoin graphs ("SOURCE,TARGET,RATING,TIME") instead get ratingWeight(RATING) in [0, 1].
 *
 * Returns a graph with size 0 if the file cannot be read or has more than
 * maxNodes vertices (then *skippedNodes holds its vertex count).
 */
static Graf ReadSnapGraph(const char* filename, int maxNodes, int* skippedNodes)
{
    Graf graf = {NULL, 0};
    *skippedNodes = 0;

    FILE* file = fopen(filename, "r");
    if (!file) {
        perror("Failed to open SNAP file");
        return graf;
    }

    EdgeList edges = {malloc(1024 * sizeof(long)), malloc(1024 * sizeof(long)), malloc(1024 * sizeof(float)), 0, 1024};
    int useRatings = SNAP_BITCOIN_RATINGS && strstr(filename, "bitcoin") != NULL;
    NameTable names = {calloc(1024, sizeof(char*)), malloc(1024 * sizeof(long)), 1024, 0};

    size_t lineCapacity = 1024;
    char* line = malloc(lineCapacity);
    long candidate = -1; // wikiElec: candidate of the current election
    long source = -1;    // wiki-RfA: source of the current vote

    while (readLine(file, &line, &lineCapacity)) {
        if (line[0] == '#' || line[0] == '\0') continue;

        if (strncmp(line, "SRC:", 4) == 0) {
            source = (line[4] != '\0') ? nameId(&names, line + 4) : -1;
            continue;
        }
        if (strncmp(line, "TGT:", 4) == 0) {
            if (source != -1 && line[4] != '\0')
                addEdge(&edges, source, nameId(&names, line + 4), -1.0f);
            source = -1;
            continue;
        }
        if (strchr(line, ':') && line[0] >= 'A' && line[0] <= 'Z' && line[1] >= 'A' && line[1] <= 'Z')
            continue; // other wiki-RfA fields (VOT:, RES:, YEA:, DAT:, TXT:)

        long a, b, rating;
        if (line[0] == 'U' && (line[1] == ' ' || line[1] == '\t')) {
            if (sscanf(line + 1, "%ld", &a) == 1) candidate = a;
            continue;
        }
        if (line[0] == 'V' && (line[1] == ' ' || line[1] == '\t')) {
            if (candidate != -1 && sscanf(line + 1, "%ld %ld", &b, &a) == 2) // b = vote, a = voter
                addEdge(&edges, a, candidate, -1.0f);
            continue;
        }

        for (char* c = line; *c; ++c)
            if (*c == ',') *c = ' ';
        int read = sscanf(line, "%ld %ld %ld", &a, &b, &rating);
        if (read >= 2)
            addEdge(&edges, a, b, (useRatings && read == 3) ? ratingWeight(rating) : -1.0f);
    }
    fclose(file);
    free(line);
    freeNameTable(&names);

    long* from = edges.from;
    long* to = edges.to;
    float* w = edges.w;
    int m = edges.m;

    // Remap ids to 0..n-1
    long* ids = malloc(2 * (size_t)m * sizeof(long) + 1);
    for (int i = 0; i < m; ++i) {
        ids[2*i] = from[i];
        ids[2*i + 1] = to[i];
    }
    qsort(ids, 2 * (size_t)m, sizeof(long), compareLongs);
    int n = 0;
    for (int i = 0; i < 2*m; ++i)
        if (n == 0 || ids[i] != ids[n - 1])
            ids[n++] = ids[i];

    if (n > maxNodes) {
        *skippedNodes = n;
    }
    else if (n > 0) {
        float** graph = allocate_graph(n);
        for (int i = 0; i < m; ++i) {
            int u = findId(ids, n, from[i]);
            int v = findId(ids, n, to[i]);
            if (u != v)
                graph[u][v] = (w[i] >= 0.0f) ? w[i] : frand();
        }
        graf.matrix = graph;
        graf.size = n;
    }

    free(ids);
    free(from);
    free(to);
    free(w);
    return graf;
}

// Check on sampled rows ------------------------------------------------------------------------------------------------

// Rows rows[0..count-1] of the reference output, row-major in ref (count x n)
typedef struct {
    const int* rows;
    int count;
    float* ref;
} RowSample;

// Buffer the child can write and the parent can read (shared mapping; on Windows the check runs in this process)
static float* createSharedFloats(size_t count)
{
#ifndef _WIN32
    void* p = mmap(NULL, count * sizeof(float), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    return (p == MAP_FAILED) ? NULL : (float*)p;
#else
    return (float*)malloc(count * sizeof(float));
#endif
}

static void freeSharedFloats(float* p, size_t count)
{
    if (p == NULL) return;
#ifndef _WIN32
    munmap(p, count * sizeof(float));
#else
    free(p);
#endif
}

// Runs in the child of the reference algorithm: copies the sampled rows of its output into the shared buffer
static int storeSampleRows(float** mat, int n, void* ctx)
{
    RowSample* s = (RowSample*)ctx;
    for (int r = 0; r < s->count; r++)
        memcpy(s->ref + (size_t)r * n, mat[s->rows[r]], (size_t)n * sizeof(float));
    return 0;
}

// Compares the sampled rows of an output with the reference rows, prints the first few differences
static int compareSampleRows(float** mat, int n, void* ctx)
{
    RowSample* s = (RowSample*)ctx;
    int diffs = 0;
    for (int r = 0; r < s->count; r++) {
        int i = s->rows[r];
        const float* ref = s->ref + (size_t)r * n;
        for (int j = 0; j < n; j++) {
            if (i == j) continue;
            if (fabs(mat[i][j] - ref[j]) >= 0.01) {
                if (diffs < 10)
                    printf("Diff [%d][%d]: %f %f \n", i, j, mat[i][j], ref[j]);
                diffs++;
            }
        }
    }
    return diffs;
}

// Runs all algorithms on one graph with the SNAP_INSTANCE_TIME limit. The first algorithm (Tree) is the reference:
// it computes the whole matrix in its child, but only SNAP_CHECK_ROWS evenly spaced rows are kept and the other
// algorithms are checked on these rows. If the reference does not finish, the others are timed but not checked.
static void runSnapInstance(float** graph, int n, AlgorithmFP* algs, int algCount, double* times, RunStatus* status)
{
    int count = n < SNAP_CHECK_ROWS ? n : SNAP_CHECK_ROWS;
    int* rows = malloc(count * sizeof(int));
    for (int r = 0; r < count; r++)
        rows[r] = (int)((long)r * n / count);
    RowSample sample = {rows, count, createSharedFloats((size_t)count * n)};

    int errors = 0;
    status[0] = RUN_CRASH;
    times[0] = -1;
    if (sample.ref != NULL)
        status[0] = RunAlgorithmTimed(graph, n, algs[0], SNAP_INSTANCE_TIME, &times[0],
                                      storeSampleRows, &sample, NULL, &errors);
    else
        printf("Cannot allocate the reference rows\n");
    int checked = (status[0] == RUN_OK);
    if (!checked)
        printf("Algorithm 0 (reference): %s, other algorithms are not checked\n", RunStatusName(status[0]));

    for (int i = 1; i < algCount; i++) {
        status[i] = RunAlgorithmTimed(graph, n, algs[i], SNAP_INSTANCE_TIME, &times[i],
                                      checked ? compareSampleRows : NULL, &sample, NULL, &errors);
        if (status[i] == RUN_WRONG)
            printf("Algorithm %d: WRONG, %d entries in %d checked rows differ from the reference\n", i, errors, count);
        else if (status[i] != RUN_OK)
            printf("Algorithm %d: %s\n", i, RunStatusName(status[i]));
    }

    freeSharedFloats(sample.ref, (size_t)count * n);
    free(rows);
}

// ---------------------------------------------------------------------------------------------------------------------

// Runs all algorithms on every graph file in SNAP-graphs. The first algorithm (Tree) is the reference the others
// are checked against on SNAP_CHECK_ROWS rows (see runSnapInstance); if it does not finish, the others are not checked.
// Every run is limited to SNAP_INSTANCE_TIME seconds; a run that exceeds it gets the limit as its time.
// The status column is ok, WRONG, TIMEOUT or CRASH (time -1).
void Run_SNAP_Test(AlgorithmFP* algs, char** algNames)
{
    int algCount = 0;
    while (algs[algCount] != NULL) {
        algCount++;
    }

    int fileCount = 0;
    char** files = listSnapFiles(SNAP_FOLDER, &fileCount);
    if (!files || fileCount == 0) {
        printf("No graph files found in %s\n", SNAP_FOLDER);
        free(files);
        return;
    }

    printf("SNAP test -> algorithm count: %d, graph count: %d\n", algCount, fileCount);

    // Create the CSV header, overwriting previous results.
    const char* snapCsv = resultPath(SNAP_CSV);
    printf("Results -> %s\n", snapCsv);
    FILE* csvFile = fopen(snapCsv, "w");
    if (csvFile == NULL) {
        perror("Cannot create SNAP_data.csv");
        return;
    }
    fprintf(csvFile, "graph,");
    for (int i = 0; i < algCount; ++i)
        fprintf(csvFile, "%s,", algNames[i]);
    for (int i = 0; i < algCount; ++i)
        fprintf(csvFile, "%s status,", algNames[i]);
    writeGraphDataHeader(csvFile);
    fclose(csvFile);

    double* times = malloc(algCount * sizeof(double));
    RunStatus* status = malloc(algCount * sizeof(RunStatus));

    for (int f = 0; f < fileCount; ++f) {
        char filename[512];
        snprintf(filename, sizeof(filename), "%s/%s", SNAP_FOLDER, files[f]);

        for (int run = 0; run < TESTRUNS; ++run) {
            int skippedNodes = 0;
            Graf graf = ReadSnapGraph(filename, SNAP_MAX_NODES, &skippedNodes);
            if (skippedNodes > 0) {
                printf("%s: skipped, %d vertices > SNAP_MAX_NODES (%d)\n",
                       files[f], skippedNodes, SNAP_MAX_NODES);
                break;
            }
            if (graf.size == 0) {
                printf("%s: no edges read, skipped\n", files[f]);
                break;
            }

            float** graph = graf.matrix;
            int n = graf.size;
            printf("%s: N = %d\n===========\n", files[f], n);

            GraphData data = getGraphData(graph, n);

            runSnapInstance(graph, n, algs, algCount, times, status);
            for (int i = 0; i < algCount; ++i) {
                printf("%-20s %8.3f s  %s\n", algNames[i], times[i], RunStatusName(status[i]));
            }

            csvFile = fopen(snapCsv, "a");
            if (csvFile != NULL) {
                fprintf(csvFile, "%s,", files[f]);
                for (int i = 0; i < algCount; ++i)
                    fprintf(csvFile, "%.3lf,", times[i]);
                for (int i = 0; i < algCount; ++i)
                    fprintf(csvFile, "%s,", RunStatusName(status[i]));
                writeGraphDataToCSV(csvFile, &data);
                fclose(csvFile);
            }

            freeGraphData(&data);
            freeGraph(graph, n);
        }
    }

    free(times);
    free(status);
    for (int i = 0; i < fileCount; ++i)
        free(files[i]);
    free(files);
}

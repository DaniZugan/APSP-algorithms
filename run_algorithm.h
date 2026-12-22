
#ifndef RUN_ALGORITHM_H
#define RUN_ALGORITHM_H

#define TESTRUNS 2 // Number of runs (on different random graph instances), returns averaged result.
#define STAR_TESTRUNS 10 // Runs per size in the star SCC test (it has only one parameter combination per size)

#ifdef __cplusplus
extern "C" {
#endif
#include <stdbool.h>
#include <stdio.h>

typedef struct {
    char *name;
    double time;
} Entry;

typedef struct {
    int vertices;
    int edges;
    double density;

    int outgoingEdges;
    int tailCount;
    int headCount;

    int wccCount;
    int* wccHistogram;
    int largestWCCVertices;
    int largestWCCEdges;

    int sccCount;
    int* sccHistogram;
    int largestSCCVertices;
    int largestSCCEdges;
} GraphData;

typedef float**(*AlgorithmFP)(float **, int);

// Time limit in seconds for one algorithm on a synthetic graph with at most LIMIT_BASE_N vertices; larger graphs
// get LARGE_INSTANCE_TIME (see InstanceLimit). A run that exceeds it is killed and its time is reported as the limit.
#define MAX_INSTANCE_TIME 60.0
#define LARGE_INSTANCE_TIME 180.0
#define LIMIT_BASE_N 4096
// Limit for the Gnutella test (larger graphs, only 8 instances).
#define GNUTELLA_INSTANCE_TIME 180.0
// Limit for the SNAP test (real graphs up to SNAP_MAX_NODES vertices).
#define SNAP_INSTANCE_TIME 3600.0 // temporary: cit-HepTh with a longer limit (was 180)

typedef enum {
    RUN_OK = 0,      // finished, output correct (or not checked)
    RUN_WRONG = 1,   // finished, check found errors
    RUN_TIMEOUT = 2, // killed after the time limit, time = limit
    RUN_CRASH = 3    // child process died (segfault, out of memory, ...), time = -1
} RunStatus;

// Checks an output matrix and returns the number of errors. Runs in the child process, so it may only read ctx.
typedef int (*CheckFP)(float** mat, int n, void* ctx);

// Shared n x n matrix that a child process can write its result into (row-major, unmap with FreeSharedMatrix)
float* CreateSharedMatrix(int n);
void FreeSharedMatrix(float* matrix, int n);

// Step time between the SCCs (SCCStepTime) reported by the last RunAlgorithmTimed run, -1 if not measured
extern double LastStepTime;

RunStatus RunAlgorithmTimed(float** graph, int n, AlgorithmFP alg, double limit, double* time,
                            CheckFP check, void* ctx, float* out, int* errors);
const char* RunStatusName(RunStatus status);

int countEdges(float** graph, int n);
float** RunAlgorithmReturnMatrix(float** graph, int n, double* time, AlgorithmFP alg);
int RunAlgorithm(float** graph, int n, double* time, AlgorithmFP alg, int checkOutput, float** reference);
double* RunTest(float** graph, int n, AlgorithmFP* algs, int* mStar);
double* RunTestWithLimit(float** graph, int n, AlgorithmFP* algs, int* mStar, double limit);
double* RunTestWithStatus(float** graph, int n, AlgorithmFP* algs, int* mStar, double limit, RunStatus* status_out);
double InstanceLimit(int n);
double** ComputeAvg(double** results, int size, int totalRuns);
int* graphHistogram(float**graph, int n, bool print);
int* findLargestSCC(float** graph, int V, int* largestSCCSize);
float** extractMaxComp(float** graph, int* histogram, int n, int* max);
void printResults(double** results, int algCount, char** algNames);
void RunTurkTest(AlgorithmFP* algs, char** algNames);
void RunTurk2Test(AlgorithmFP* algs, char** algNames);
void RunlgNTest(AlgorithmFP* algs, char** algNames);
void RunN_1Test(AlgorithmFP* algs, char** algNames);
void RunSparseTest(AlgorithmFP* algs, char** algNames);
void RunSCCsTest(AlgorithmFP* algs, char** algNames);
void RunCompleteTest(AlgorithmFP* algs, char** algNames, int unit);
void RunGnutellaTest(AlgorithmFP* algs, char** algNames);
void RunTxtTest(AlgorithmFP* algs, char** algNames);

GraphData getGraphData(float** graph, int n);
void writeGraphDataToCSV(FILE *csvFile, const GraphData *data);
void writeGraphDataHeader(FILE *csvFile);
void freeGraphData(GraphData* data);

#ifdef __cplusplus
}
#endif

#endif //RUN_ALGORITHM_H

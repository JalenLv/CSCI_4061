#define _GNU_SOURCE

#include <errno.h>
#include <netdb.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include "connection_queue.h"
#include "http.h"

#define DEBUG 0
#define DEBUG_PRINT(...)                                                       \
    do {                                                                       \
        if (DEBUG) {                                                           \
            fprintf(stderr, "DEBUG: " __VA_ARGS__);                            \
        }                                                                      \
    } while (0)
#define DEBUG_CODE(...)                                                        \
    do {                                                                       \
        if (DEBUG) {                                                           \
            __VA_ARGS__                                                        \
        }                                                                      \
    } while (0)

#define N_THREADS 5

int keep_going = 1;
const char *serve_dir;

void handle_sigint(int signo) { keep_going = 0; }

static void *work(void *arg) {
    connection_queue_t *queue = (connection_queue_t *)arg;

    while (1) {
        DEBUG_PRINT("Worker thread waiting for a connection...\n");
        int client_fd = connection_queue_dequeue(queue);
        if (client_fd == -1) {
            return NULL;
        }
        DEBUG_PRINT("Worker thread got a connection\n");

        char resource_name[256];
        if (read_http_request(client_fd, resource_name) == -1) {
            close(client_fd);
            continue;
        }

        char *resource_path =
            malloc(strlen(serve_dir) + strlen(resource_name) + 2);
        if (resource_path == NULL) {
            perror("malloc");
            close(client_fd);
            continue;
        }
        sprintf(resource_path, "%s/%s", serve_dir, resource_name);
        DEBUG_PRINT("Resource path: %s\n", resource_path);

        if (write_http_response(client_fd, resource_path) == -1) {
            free(resource_path);
            close(client_fd);
            continue;
        }

        free(resource_path);
        close(client_fd);
    }

    return NULL; // Unreachable
}

int main(int argc, char **argv) {
    // First argument is directory to serve, second is port
    if (argc != 3) {
        printf("Usage: %s <directory> <port>\n", argv[0]);
        return 1;
    }
    // Uncomment the lines below to use these definitions
    serve_dir = argv[1];
    const char *port = argv[2];

    // install signal handler for SIGINT
    struct sigaction sa_int;
    sa_int.sa_handler = handle_sigint;
    sigemptyset(&sa_int.sa_mask);
    sa_int.sa_flags = 0;
    if (sigaction(SIGINT, &sa_int, NULL) == -1) {
        perror("sigaction");
        return 1;
    }
    DEBUG_PRINT("SIGINT handler installed\n");

    // Ignore SIGPIPE
    struct sigaction sa_pipe;
    sa_pipe.sa_handler = SIG_IGN;
    sigemptyset(&sa_pipe.sa_mask);
    sa_pipe.sa_flags = 0;
    if (sigaction(SIGPIPE, &sa_pipe, NULL) == -1) {
        perror("sigaction");
        return 1;
    }
    DEBUG_PRINT("SIGPIPE ignored\n");

    // Get address info for the server
    struct addrinfo hints = {.ai_family = AF_UNSPEC,
                             .ai_socktype = SOCK_STREAM,
                             .ai_flags = AI_PASSIVE};
    struct addrinfo *res;
    int err = getaddrinfo(NULL, port, &hints, &res);
    if (err != 0) {
        fprintf(stderr, "getaddrinfo: %s\n", gai_strerror(err));
        return 1;
    }
    DEBUG_PRINT("Address information obtained\n");

    // Create socket, bind, and listen
    int sock_fd = socket(res->ai_family, res->ai_socktype, res->ai_protocol);
    if (sock_fd == -1) {
        perror("socket");
        freeaddrinfo(res);
        return 1;
    }
    DEBUG_PRINT("Socket created\n");

    DEBUG_CODE(int opt = 1; setsockopt(sock_fd, SOL_SOCKET, SO_REUSEADDR, &opt,
                                       sizeof(opt)););

    if (bind(sock_fd, res->ai_addr, res->ai_addrlen) == -1) {
        perror("bind");
        close(sock_fd);
        freeaddrinfo(res);
        return 1;
    }
    DEBUG_PRINT("Socket bound\n");

    freeaddrinfo(res); // No longer need addrinfo

    if (listen(sock_fd, 5) == -1) {
        perror("listen");
        close(sock_fd);
        return 1;
    }
    DEBUG_PRINT("Listening on port %s\n", port);

    connection_queue_t queue;
    if (connection_queue_init(&queue) == -1) {
        fprintf(stderr, "connection_queue_init failed\n");
        close(sock_fd);
        return 1;
    }

    // Create a thread pool
    // First block all signals in the main thread, so that the worker threads
    // inherit this mask
    sigset_t new, old;
    sigfillset(&new);
    if (sigprocmask(SIG_SETMASK, &new, &old) == -1) {
        perror("sigprocmask");
        connection_queue_free(&queue);
        close(sock_fd);
        return 1;
    }
    DEBUG_PRINT("All signals blocked in main thread\n");

    pthread_t threads[N_THREADS];
    int rst;
    for (int i = 0; i < N_THREADS; i++) {
        if ((rst = pthread_create(&threads[i], NULL, work, &queue)) != 0) {
            fprintf(stderr, "pthread_create: %s\n", strerror(rst));
            connection_queue_shutdown(&queue);
            for (int j = 0; j < i; j++)
                pthread_join(threads[j], NULL);
            connection_queue_free(&queue);
            close(sock_fd);
            return 1;
        }
    }
    DEBUG_PRINT("%d worker threads created\n", N_THREADS);

    // Restore the original signal mask
    if (sigprocmask(SIG_SETMASK, &old, NULL) == -1) {
        perror("sigprocmask");
        connection_queue_shutdown(&queue);
        for (int i = 0; i < N_THREADS; i++)
            pthread_join(threads[i], NULL);
        connection_queue_free(&queue);
        close(sock_fd);
        return 1;
    }
    DEBUG_PRINT("Original signal mask restored\n");

    // Main loop
    while (keep_going) {
        DEBUG_PRINT("\n");
        DEBUG_PRINT("Waiting for a connection...\n");
        int client_fd = accept(sock_fd, NULL, NULL);
        if (client_fd == -1) {
            if (errno != EINTR)
                perror("accept");
            continue;
        }
        DEBUG_PRINT("Connection accepted\n");

        if (connection_queue_enqueue(&queue, client_fd) == -1) {
            if (errno != EINTR)
                fprintf(stderr, "connection_queue_enqueue failed\n");
            close(client_fd);
            continue;
        }
    }

    connection_queue_shutdown(&queue);
    for (int i = 0; i < N_THREADS; i++)
        pthread_join(threads[i], NULL);
    connection_queue_free(&queue);
    close(sock_fd);
    return 0;
}

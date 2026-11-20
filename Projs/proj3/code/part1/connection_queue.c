#include "connection_queue.h"

#include <stdio.h>
#include <string.h>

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

static void report(const char *func, int err) {
    fprintf(stderr, "%s: %s\n", func, strerror(err));
}

int connection_queue_init(connection_queue_t *queue) {
    *queue = (connection_queue_t){0};
    // init always returns 0
    pthread_mutex_init(&queue->lock, NULL);
    pthread_cond_init(&queue->not_empty, NULL);
    pthread_cond_init(&queue->not_full, NULL);
    return 0;
}

int connection_queue_enqueue(connection_queue_t *queue, int connection_fd) {
    int result;
    if ((result = pthread_mutex_lock(&queue->lock)) != 0) {
        report("pthread_mutex_lock", result);
        return -1;
    }

    while (queue->length >= CAPACITY && !queue->shutdown)
        if ((result = pthread_cond_wait(&queue->not_full, &queue->lock)) != 0) {
            report("pthread_cond_wait", result);
            pthread_mutex_unlock(&queue->lock);
            return -1;
        }

    if (queue->shutdown) {
        DEBUG_PRINT("Shutting down\n");
        pthread_mutex_unlock(&queue->lock);
        return -1;
    }

    queue->client_fds[queue->write_idx] = connection_fd;
    queue->write_idx = (queue->write_idx + 1) % CAPACITY;
    queue->length++;

    if ((result = pthread_cond_signal(&queue->not_empty)) != 0) {
        report("pthread_cond_signal", result);
        pthread_mutex_unlock(&queue->lock);
        return -1;
    }

    if ((result = pthread_mutex_unlock(&queue->lock)) != 0) {
        report("pthread_mutex_unlock", result);
        return -1;
    }
    return 0;
}

int connection_queue_dequeue(connection_queue_t *queue) {
    int rst;
    if ((rst = pthread_mutex_lock(&queue->lock)) != 0) {
        report("pthread_mutex_lock", rst);
        return -1;
    }

    while (queue->length == 0 && !queue->shutdown) {
        if ((rst = pthread_cond_wait(&queue->not_empty, &queue->lock)) != 0) {
            report("pthread_cond_wait", rst);
            pthread_mutex_unlock(&queue->lock);
            return -1;
        }
    }

    if (queue->shutdown && queue->length == 0) {
        DEBUG_PRINT("Shutting down\n");
        pthread_mutex_unlock(&queue->lock);
        return -1;
    }

    int client_fd = queue->client_fds[queue->read_idx];
    queue->read_idx = (queue->read_idx + 1) % CAPACITY;
    queue->length--;

    if ((rst = pthread_cond_signal(&queue->not_full)) != 0) {
        report("pthread_cond_signal", rst);
        pthread_mutex_unlock(&queue->lock);
        return -1;
    }

    if ((rst = pthread_mutex_unlock(&queue->lock)) != 0) {
        report("pthread_mutex_unlock", rst);
        return -1;
    }
    return client_fd;
}

int connection_queue_shutdown(connection_queue_t *queue) {
    int result;
    if ((result = pthread_mutex_lock(&queue->lock)) != 0) {
        report("pthread_mutex_lock", result);
        return -1;
    }

    queue->shutdown = 1;

    if ((result = pthread_cond_broadcast(&queue->not_empty)) != 0) {
        report("pthread_cond_broadcast", result);
        pthread_mutex_unlock(&queue->lock);
        return -1;
    }
    if ((result = pthread_cond_broadcast(&queue->not_full)) != 0) {
        report("pthread_cond_broadcast", result);
        pthread_mutex_unlock(&queue->lock);
        return -1;
    }

    if ((result = pthread_mutex_unlock(&queue->lock)) != 0) {
        report("pthread_mutex_unlock", result);
        return -1;
    }
    return 0;
}

int connection_queue_free(connection_queue_t *queue) {
    int result;
    int ret = 0;
    if ((result = pthread_mutex_destroy(&queue->lock)) != 0) {
        report("pthread_mutex_destroy", result);
        ret = -1;
    }
    if ((result = pthread_cond_destroy(&queue->not_empty)) != 0) {
        report("pthread_cond_destroy", result);
        ret = -1;
    }
    if ((result = pthread_cond_destroy(&queue->not_full)) != 0) {
        report("pthread_cond_destroy", result);
        ret = -1;
    }
    return ret;
}

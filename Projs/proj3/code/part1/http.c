#include "http.h"

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define DEBUG 0
#define DEBUG_PRINT(...)                                                       \
    do {                                                                       \
        if (DEBUG) {                                                           \
            fprintf(stderr, "DEBUG: " __VA_ARGS__);                            \
        }                                                                      \
    } while (0)

#define BUFSIZE 512

const char *get_mime_type(const char *file_extension) {
    const char *unknown_type = "application/octet-stream";
    if (file_extension == NULL)
        return unknown_type;

    if (strcmp(".txt", file_extension) == 0) {
        return "text/plain";
    } else if (strcmp(".html", file_extension) == 0) {
        return "text/html";
    } else if (strcmp(".jpg", file_extension) == 0) {
        return "image/jpeg";
    } else if (strcmp(".png", file_extension) == 0) {
        return "image/png";
    } else if (strcmp(".pdf", file_extension) == 0) {
        return "application/pdf";
    } else if (strcmp(".mp3", file_extension) == 0) {
        return "audio/mpeg";
    }

    return unknown_type;
}

int read_http_request(int fd, char *resource_name) {
    char buf[BUFSIZE];

    // Read the request
    ssize_t total_bytes_read = 0;
    while (1) {
        ssize_t bytes_read =
            read(fd, buf + total_bytes_read, BUFSIZE - total_bytes_read - 1);
        if (bytes_read == -1) {
            if (errno != EINTR)
                perror("read");
            return -1;
        } else if (bytes_read == 0) {
            fprintf(stderr, "connection closed unexpectedly\n");
            return -1;
        }
        total_bytes_read += bytes_read;
        buf[total_bytes_read] = '\0';

        // Check if we have reached the end of the request headers
        if (total_bytes_read >= 4 && strstr(buf, "\r\n\r\n") != NULL)
            break;
    }

    // Parse the request lines.
    // Need only the first line. Discard the rest.
    char *saveptr = NULL;
    char *line = strtok_r(buf, "\r\n", &saveptr), *method, *resource, *version;
    saveptr = NULL;
    if ((method = strtok_r(line, " ", &saveptr)) == NULL ||
        (resource = strtok_r(NULL, " ", &saveptr)) == NULL ||
        (version = strtok_r(NULL, " ", &saveptr)) == NULL) {
        fprintf(stderr, "invalid request line\n");
        return -1;
    }

    DEBUG_PRINT("Method: %s\n", method);
    DEBUG_PRINT("Resource: %s\n", resource);
    DEBUG_PRINT("Version: %s\n", version);

    if (strcmp(method, "GET") != 0) {
        fprintf(stderr, "unsupported method: %s\n", method);
        return -1;
    }
    if (strcmp(version, "HTTP/1.0") != 0 && strcmp(version, "HTTP/1.1") != 0) {
        fprintf(stderr, "unsupported HTTP version: %s\n", version);
        return -1;
    }

    strcpy(resource_name, resource);
    return 0;
}

static int write_all(int fd, const char *buf, size_t count) {
    size_t total_written = 0;
    while (total_written < count) {
        ssize_t bytes_written =
            write(fd, buf + total_written, count - total_written);
        if (bytes_written == -1) {
            if (errno != EINTR)
                perror("write");
            return -1;
        }
        total_written += bytes_written;
    }
    return 0;
}

static int write_404(int fd) {
    const char *response = "HTTP/1.0 404 Not Found\r\n"
                           "Content-Length: 0\r\n"
                           "\r\n";
    if (write_all(fd, response, strlen(response)) == -1) {
        if (errno != EINTR)
            fprintf(stderr, "write_all failed\n");
        return -1;
    }
    return 0;
}

int write_http_response(int fd, const char *resource_path) {
    int res_fd = open(resource_path, O_RDONLY);
    if (res_fd == -1) {
        if (errno == ENOENT || errno == ENOTDIR) {
            // No entry or partial path is not a directory
            // Send 404 Not Found
            DEBUG_PRINT("Resource not found: %s\n", resource_path);
            if (write_404(fd) == -1) {
                if (errno != EINTR)
                    fprintf(stderr, "write_404 failed\n");
                return -1;
            }
            return 0;
        } else {
            if (errno != EINTR)
                perror("open");
            return -1;
        }
    }
    DEBUG_PRINT("Resource opened: %s\n", resource_path);

    struct stat st;
    if (fstat(res_fd, &st) == -1) {
        if (errno != EINTR)
            perror("fstat");
        close(res_fd);
        return -1;
    }

    // A directory or special file, send 404 Not Found
    if (!S_ISREG(st.st_mode)) {
        DEBUG_PRINT("Resource is not a regular file: %s\n", resource_path);
        if (write_404(fd) == -1) {
            if (errno != EINTR)
                fprintf(stderr, "write_404 failed\n");
            close(res_fd);
            return -1;
        }
        close(res_fd);
        return 0;
    }

    const char *content_type = get_mime_type(strrchr(resource_path, '.'));
    char content_length[32];
    snprintf(content_length, sizeof(content_length), "%ld", st.st_size);

    const char *res_header[] = {
        "HTTP/1.0 200 OK\r\n", "Content-Type: ", content_type, "\r\n",
        "Content-Length: ",    content_length,   "\r\n",       "\r\n",
    };
    for (int i = 0; i < sizeof(res_header) / sizeof(res_header[0]); i++) {
        if (write_all(fd, res_header[i], strlen(res_header[i])) == -1) {
            if (errno != EINTR)
                fprintf(stderr, "write_all failed\n");
            close(res_fd);
            return -1;
        }
    }

    char buf[BUFSIZE];
    ssize_t bytes_read;
    while ((bytes_read = read(res_fd, buf, BUFSIZE)) > 0) {
        if (write_all(fd, buf, bytes_read) == -1) {
            if (errno != EINTR)
                fprintf(stderr, "write_all failed\n");
            close(res_fd);
            return -1;
        }
    }
    if (bytes_read == -1) {
        if (errno != EINTR)
            perror("read");
        close(res_fd);
        return -1;
    }

    DEBUG_PRINT("Sent %ld bytes of resource data\n", st.st_size);

    close(res_fd);
    return 0;
}

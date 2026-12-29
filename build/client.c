#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#define BUFFER_SIZE 1024

int main(int argc, char *argv[])
{
    int sockfd;
    struct sockaddr_un addr;
    char buffer[BUFFER_SIZE];

    // config.py makes the same one
    const char *runtime_dir = getenv("XDG_RUNTIME_DIR");
    const char *display = getenv("WAYLAND_DISPLAY");
    if (!runtime_dir || !display)
    {
        fprintf(stderr, "XDG_RUNTIME_DIR or WAYLAND_DISPLAY is not set.\n");
        return 1;
    }
    const char *slash = strrchr(display, '/');
    if (slash)
        display = slash + 1;

    char socket_path[BUFFER_SIZE];
    if (snprintf(socket_path, sizeof(socket_path), "%s/plasmayou-%s/socket", runtime_dir, display) >= (int)sizeof(socket_path))
    {
        fprintf(stderr, "Socket path too long.\n");
        return 1;
    }

    if (argc < 2)
    {
        fprintf(stderr, "Usage: %s <command> [args...]\n", argv[0]);
        return 1;
    }

    char command[BUFFER_SIZE] = {0};
    int arg_start = 1;
    if (argc > 1 && strcmp(argv[1], "--") == 0)
    {
        arg_start = 2;
    }

    // the shell runs in another folder, so it needs the whole path
    char wallpaper[PATH_MAX];
    if (argc == arg_start + 2 && strcmp(argv[arg_start], "wallpaper") == 0)
    {
        char **path = &argv[arg_start + 1];
        if (**path != '/' && strcmp(*path, "random") != 0 && realpath(*path, wallpaper))
            *path = wallpaper;
    }

    for (int i = arg_start; i < argc; ++i)
    {
        if (strlen(command) + strlen(argv[i]) + 1 >= BUFFER_SIZE)
        {
            fprintf(stderr, "Command too long.\n");
            return 1;
        }
        strncat(command, argv[i], BUFFER_SIZE - strlen(command) - 1);
        if (i < argc - 1)
        {
            strncat(command, " ", BUFFER_SIZE - strlen(command) - 1);
        }
    }

    sockfd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (sockfd == -1)
    {
        perror("socket");
        return 1;
    }

    memset(&addr, 0, sizeof(struct sockaddr_un));
    addr.sun_family = AF_UNIX;

    if (strlen(socket_path) >= sizeof(addr.sun_path))
    {
        fprintf(stderr, "Socket path too long for sockaddr_un.\n");
        close(sockfd);
        return 1;
    }

    strncpy(addr.sun_path, socket_path, sizeof(addr.sun_path) - 1);
    addr.sun_path[sizeof(addr.sun_path) - 1] = '\0';

    if (connect(sockfd, (struct sockaddr *)&addr, sizeof(struct sockaddr_un)) == -1)
    {
        fprintf(stderr, "PlasmaYou isn't running here. (%s: %s)\n", socket_path, strerror(errno));
        close(sockfd);
        return 1;
    }

    if (send(sockfd, command, strlen(command), 0) == -1)
    {
        perror("send");
        close(sockfd);
        return 1;
    }

    // the first byte is how it went, the rest is text
    char status = 1;
    ssize_t num_read;
    if (read(sockfd, &status, 1) == -1)
    {
        perror("read");
    }
    while ((num_read = read(sockfd, buffer, BUFFER_SIZE - 1)) > 0)
    {
        buffer[num_read] = '\0';
        fputs(buffer, stdout);
    }
    if (num_read < 0)
    {
        perror("read");
    }
    if (num_read >= 0 && (num_read == 0 || buffer[num_read - 1] != '\n'))
    {
        putchar('\n');
    }

    close(sockfd);
    return status;
}

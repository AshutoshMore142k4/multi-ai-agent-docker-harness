"""Create and destroy sandbox containers. Nothing outside sandbox/ imports this file."""
import docker

from config import get_settings

LABEL = {"forge": "1"}


def _client():
    return docker.from_env()


def create_container():
    """Start one locked-down container that idles until we exec commands in it."""
    return _client().containers.run(
        get_settings().sandbox_image,
        command=["sleep", "infinity"],
        detach=True,
        working_dir="/workspace",
        user="1000:1000",                 # non-root
        mem_limit="512m",                 # memory cap
        memswap_limit="512m",             # and no swap on top of it
        nano_cpus=1_000_000_000,          # 1 CPU
        pids_limit=128,                   # stops fork bombs
        network_disabled=True,            # no internet for the agent
        cap_drop=["ALL"],
        security_opt=["no-new-privileges"],
        tmpfs={"/tmp": "size=128m"},
        ulimits=[docker.types.Ulimit(name="fsize", soft=100 * 1024 * 1024, hard=100 * 1024 * 1024)],
        init=True,                        # reaps orphaned background processes
        labels=LABEL,
    )


def ping():
    _client().ping()


def destroy_container(container):
    try:
        container.remove(force=True)
    except docker.errors.NotFound:
        pass


def cleanup_leftovers():
    """Called on server start: no run survives a restart, so every labelled container is junk."""
    leftovers = _client().containers.list(all=True, filters={"label": "forge=1"})
    for c in leftovers:
        destroy_container(c)
    return len(leftovers)

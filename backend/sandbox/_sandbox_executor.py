"""Run commands and move files in and out of a container. Private to sandbox/."""
import io
import posixpath
import tarfile
import time
import zipfile

WORKDIR = "/workspace"
MAX_OUTPUT = 8000  # characters sent back to the LLM
MAX_LISTED = 500  # entries returned by list_files
MAX_EXPORT = 50 * 1024 * 1024  # bytes of workspace tar we are willing to zip

# Output goes to a file inside the container and only its tail comes back: the API process never buffers
# it all, and a background process (`server &`) cannot hold the exec stream open.
_RUN = (
    'f=$(mktemp); timeout -k 5 "$1" sh -c "$2" >"$f" 2>&1 </dev/null; code=$?; '
    'tail -c "$3" "$f"; rm -f "$f"; exit $code'
)


class WorkspaceTooLarge(Exception):
    pass


def _truncate(text):
    if len(text) <= MAX_OUTPUT:
        return text
    return "...[truncated]...\n" + text[-MAX_OUTPUT:]


def safe_path(path):
    """Resolve a path inside /workspace, or raise. Blocks ../../etc/passwd tricks."""
    full = posixpath.normpath(posixpath.join(WORKDIR, path or "."))
    if full != WORKDIR and not full.startswith(WORKDIR + "/"):
        raise ValueError(f"path escapes the workspace: {path}")
    return full


def exec_cmd(container, cmd, timeout=30):
    # exec_run has no timeout option, so coreutils `timeout` enforces one inside the container
    result = container.exec_run(
        ["sh", "-c", _RUN, "run", str(timeout), cmd, str(MAX_OUTPUT + 1)], workdir=WORKDIR
    )
    output = (result.output or b"").decode(errors="replace")
    if result.exit_code == 124:
        output += f"\n[killed after {timeout}s]"
    elif result.exit_code == 137:
        output += "\n[killed: time or memory limit]"
    return result.exit_code, _truncate(output)


def write_file(container, path, content):
    full = safe_path(path)
    folder, name = posixpath.split(full)
    container.exec_run(["mkdir", "-p", folder])
    data = content.encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.uid, info.gid, info.mtime = len(data), 0o644, 1000, 1000, int(time.time())
        tar.addfile(info, io.BytesIO(data))
    container.put_archive(folder, buf.getvalue())
    return f"wrote {len(data)} bytes to {posixpath.relpath(full, WORKDIR)}"


def read_file(container, path):
    # `timeout` covers a symlink to something endless such as /dev/zero
    result = container.exec_run(["timeout", "10", "tail", "-c", str(MAX_OUTPUT + 1), "--", safe_path(path)])
    text = (result.output or b"").decode(errors="replace")
    if result.exit_code != 0:
        raise FileNotFoundError(text.strip() or path)
    return _truncate(text)


def list_files(container, path="."):
    full = safe_path(path)
    find = 'find "$1" -maxdepth 3 -not -path "*/.*" | head -n "$2"'
    result = container.exec_run(["timeout", "10", "sh", "-c", find, "find", full, str(MAX_LISTED)])
    lines = (result.output or b"").decode(errors="replace").splitlines()
    rel = [posixpath.relpath(line, WORKDIR) for line in lines if line != WORKDIR]
    return "\n".join(sorted(rel)) or "(empty)"


def export_zip(container):
    """get_archive returns a tar stream; convert it so callers only ever see a zip."""
    stream, _ = container.get_archive(WORKDIR)
    chunks, size = [], 0
    for chunk in stream:
        size += len(chunk)
        if size > MAX_EXPORT:
            raise WorkspaceTooLarge(f"the workspace is larger than {MAX_EXPORT // (1024 * 1024)} MB")
        chunks.append(chunk)
    tar_bytes = b"".join(chunks)
    out = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as tar, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for member in tar.getmembers():
            if member.isfile():
                name = member.name.split("/", 1)[1] if "/" in member.name else member.name
                source = tar.extractfile(member)
                assert source  # always set for a regular file
                zf.writestr(name, source.read())
    return out.getvalue()

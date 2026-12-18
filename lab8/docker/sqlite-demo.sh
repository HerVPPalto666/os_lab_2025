#!/bin/bash
set -euo pipefail
cd /lab/task1
python -m coverage run --source=sqlitefs,database -m unittest -v
python -m coverage report --fail-under=81
demo=$(mktemp -d)
mkdir "$demo/fs"
mount_fs() {
    python sqlitefs.py "$demo/fs" --database "$demo/demo.db" --foreground &
    pid=$!
    for _ in {1..50}; do
        mountpoint -q "$demo/fs" && return 0
        kill -0 "$pid" || return 1
        sleep 0.1
    done
    return 1
}
unmount_fs() { fusermount -u "$demo/fs" && wait "$pid"; }
trap 'if mountpoint -q "$demo/fs"; then unmount_fs; fi' EXIT
mount_fs
mkdir "$demo/fs/project"
echo "Привет, ПИН-33!" > "$demo/fs/project/demo.txt"
unmount_fs
mount_fs
ls -l "$demo/fs/project"
grep -Fx "Привет, ПИН-33!" "$demo/fs/project/demo.txt"
unmount_fs

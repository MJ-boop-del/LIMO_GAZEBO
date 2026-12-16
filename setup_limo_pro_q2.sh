#!/usr/bin/env bash
# Run from the LIMO PRO host. Place this file next to final_q2/ in the Q2 repository.
set -euo pipefail

if [[ $# -ne 1 || ! ${1:-} =~ ^[0-9]+$ ]]; then
    printf 'Usage: bash setup_q2_container.sh ROS_DOMAIN_ID\n' >&2
    exit 2
fi

domain_id="$1"
image='myeongjaeko/final_race:arm64-v1'
container='limo_pro_q2'
code_dir="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
map_dir="$HOME/Documents/limo_real_maps"

if [[ ! -r "$code_dir/final_q2/prep.sh" ]]; then
    printf 'Cannot read %s/final_q2/prep.sh\nPlace this script in the root of the downloaded Q2 repository.\n' "$code_dir" >&2
    exit 1
fi

mkdir -p -- "$map_dir"

printf 'Checking Docker server...\n'
sudo docker version --format '{{.Server.Version}}'
existing="$(sudo docker container ls --all --format '{{.Names}}')"
if [[ $'\n'"${existing}"$'\n' == *$'\n'"${container}"$'\n'* ]]; then
    printf 'Container %s already exists. Check it before creating another.\n' "$container" >&2
    sudo docker ps -a --filter "name=$container"
    exit 1
fi

printf 'Downloading ARM64 image %s...\n' "$image"
sudo docker pull --platform linux/arm64 "$image"
platform="$(sudo docker image inspect "$image" --format '{{.Os}}/{{.Architecture}}')"
if [[ "$platform" != linux/arm64 ]]; then
    printf 'Expected linux/arm64, got %s for %s.\n' "$platform" "$image" >&2
    exit 1
fi

printf 'Creating %s with ROS_DOMAIN_ID=%s...\n' "$container" "$domain_id"
sudo docker create -it --name "$container" \
    --network host --ipc host \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -e "ROS_DOMAIN_ID=$domain_id" -e ROS_LOCALHOST_ONLY=0 \
    --mount "type=bind,src=$code_dir,dst=/work/LIMO_GAZEBO" \
    --mount "type=bind,src=$map_dir,dst=/work/limo_real_maps" \
    -w /work/LIMO_GAZEBO \
    "$image" bash

printf 'Container created. To start and enter it: sudo docker start -ai %s\n' "$container"

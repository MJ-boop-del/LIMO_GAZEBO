#!/usr/bin/env bash
# Run from the existing Q2 project with final_q2/ in its root.
# Usage: bash final_q2/prep.sh [map_yaml] [global_path_csv]
# Start the driver and AMCL and set the initial pose first.
set -euo pipefail

if (( $# > 2 )); then
    printf 'Usage: bash %s [map_yaml] [global_path_csv]\n' "$0" >&2
    exit 2
fi

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
map_dir="${MAP_DIR:-$HOME/Documents/limo_real_maps}"
map_yaml="${1:-$map_dir/limo_map.yaml}"
csv_path="${2:-$(dirname -- "$map_yaml")/global_path_generated.csv}"
race_dir="$project_dir/raceline/Raceline-Optimization"
planner_dir="$project_dir/planner_test/nature-stack"
node_pids=()

for command_name in python3 ros2 timeout realpath; do
    if ! command -v "$command_name" >/dev/null; then
        printf 'Command unavailable: %s. Check the ROS 2 environment.\n' "$command_name" >&2
        exit 1
    fi
done

for required_file in "$map_yaml" "$csv_path" \
    "$race_dir/publish_generated_global_path.py" \
    "$race_dir/path_follower.py" "$race_dir/local_path_follower.py" \
    "$planner_dir/frenet_local_planner.py" "$project_dir/final_q2/command_output.py"; do
    if [[ ! -f "$required_file" || ! -r "$required_file" ]]; then
        printf 'Missing or unreadable file: %s\n' "$required_file" >&2
        exit 1
    fi
done

map_yaml="$(realpath -- "$map_yaml")"
csv_path="$(realpath -- "$csv_path")"

cleanup() {
    if (( ${#node_pids[@]} )); then
        kill "${node_pids[@]}" 2>/dev/null || true
        wait "${node_pids[@]}" 2>/dev/null || true
    fi
}

start_node() {
    local script_dir="$1"
    shift
    (
        cd -- "$script_dir"
        exec python3 -u "$@"
    ) &
    node_pids+=("$!")
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

start_node "$race_dir" publish_generated_global_path.py --ros-args \
    -p use_sim_time:=false \
    -p csv_path:="$csv_path" \
    -p map_yaml:="$map_yaml"

printf 'Waiting for /global_path...\n'
if ! timeout 20s ros2 topic echo /global_path nav_msgs/msg/Path --once \
    --qos-durability transient_local --field header >/dev/null; then
    printf 'No /global_path received. Check the publisher logs, map, CSV and AMCL initial pose.\n' >&2
    exit 1
fi

start_node "$race_dir" path_follower.py --ros-args \
    -p use_sim_time:=false -r /cmd_vel:=/global_cmd_vel

start_node "$race_dir" local_path_follower.py --ros-args \
    -p use_sim_time:=false -r /cmd_vel:=/local_cmd_vel \
    -r /nature/local_path:=/limo/validated_local_path

start_node "$planner_dir" frenet_local_planner.py --ros-args \
    -p use_sim_time:=false -p max_horizon:=8.0 -p max_curvature:="${Q2_MAX_CURVATURE:-1.30}"

start_node "$project_dir/final_q2" command_output.py --ros-args \
    -p driver_node:="${Q2_DRIVER_NODE:-/limo/limo_base}" \
    -p max_steering_angle:="${Q2_MAX_STEERING_ANGLE:-0.48}" \
    -p twist_yaw_gain:="${Q2_TWIST_YAW_GAIN:-1.0}"

printf 'Preparation nodes started. Check topic connections before running the manager.\n'
node_status=0
wait -n "${node_pids[@]}" || node_status=$?
printf 'A preparation node exited (status %s). Stopping the other preparation nodes.\n' "$node_status" >&2
exit 1

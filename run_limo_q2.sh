#!/usr/bin/env bash
# 저장소 최상위에서 일반 사용자로 실행. Docker 명령에만 sudo 적용.
set -euo pipefail
image=myeongjaeko/final_race:arm64-v1
name=limo_pro_q2_backup
domain=${1:-${ROS_DOMAIN_ID:-}}
mode=${2:-auto}
fail() { echo "[Q2] $*" >&2; exit 1; }
[[ $EUID != 0 ]] || fail "sudo bash 대신 bash run_limo_q2.sh 번호 로 실행하세요."
[[ $# -le 2 && $domain =~ ^(0|[1-9][0-9]{0,2})$ && $domain -le 232 ]] || fail '사용법: bash run_limo_q2.sh 도메인번호 [--offline|--pull]'
[[ $mode == auto || $mode == --offline || $mode == --pull ]] || fail "옵션을 확인하세요."
code=$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
maps="$HOME/Documents/limo_real_maps"
for f in final_q2/prep.sh final_q2/command_output.py final_q2/localize.launch.py planner_test/nature-stack/q2_manager.py; do
  [[ -r "$code/$f" ]] || fail "파일 확인 필요: $code/$f"
done
mkdir -p "$maps"
[[ -w $maps ]] || fail "지도 폴더에 쓸 수 없습니다: $maps"
sudo docker version --format '{{.Server.Version}}'
names=$(sudo docker ps -a --format '{{.Names}}')
if grep -Fxq "$name" <<<"$names"; then
  sudo docker ps -a --filter "name=$name"
  fail "같은 이름이 있습니다. 본인의 동일 설정일 때만 실행 중이면 sudo docker exec -it $name bash, 정지 상태면 sudo docker start -ai $name"
fi
if [[ $mode == --pull ]] || ! sudo docker image inspect "$image" >/dev/null 2>&1; then
  [[ $mode != --offline ]] || fail "로컬 이미지가 없습니다. 온라인 준비 시간에 다운로드하세요."
  echo "[Q2] 이미지 다운로드 중: $image"
  sudo docker pull --platform linux/arm64 "$image"
else
  echo "[Q2] 기존 이미지 사용: $image"
fi
platform=$(sudo docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image")
[[ $platform == linux/arm64 ]] || fail "이미지 플랫폼 확인 필요: $platform"
echo "[Q2] $name / 도메인 $domain / 지도 $maps"
echo "[Q2] 접속 후 source /opt/ros/humble/setup.bash 실행. 이 탭은 종료하지 마세요."
exec sudo docker run -it \
  --name "$name" --network host --ipc host \
  --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -e "ROS_DOMAIN_ID=$domain" -e ROS_LOCALHOST_ONLY=0 \
  -v "$code:/work/LIMO_GAZEBO" \
  -v "$maps:/work/limo_real_maps" \
  -w /work/LIMO_GAZEBO "$image" bash

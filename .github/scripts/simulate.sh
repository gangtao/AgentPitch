#!/usr/bin/env bash
# Steps of the Simulate workflow. The log of this script is public: it says how
# far it got and never what a tool or git had to say about the content.
set -euo pipefail

TOOL=season_check ARGS="--rounds 1 --first-seed 1" CONTENT_REF=main
if [ -f .github/simulate.env ]; then
  while IFS='=' read -r key value; do
    case "$key" in TOOL) TOOL=$value ;; ARGS) ARGS=$value ;; CONTENT_REF) CONTENT_REF=$value ;; esac
  done < .github/simulate.env
fi
case "$TOOL" in season_check|calibrate_clubs) ;; *) echo "unknown tool"; exit 1 ;; esac
read -ra args <<< "$ARGS"
[ -n "${CONTENT_TOKEN:-}" ] || { echo "The secret CONTENT_TOKEN is missing."; exit 1; }
# Password of the files that travel between the jobs; it cannot lead back to the token.
KEY=$(printf 'agent-pitch-results:%s' "$CONTENT_TOKEN" | sha256sum | cut -d' ' -f1)

content_git() {   # the token goes into a header, not into an address or a file
  local auth
  auth=$(printf 'x-access-token:%s' "$CONTENT_TOKEN" | base64 -w0)
  echo "::add-mask::$auth"
  GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.https://github.com/.extraheader \
    GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $auth" git "$@" > /dev/null 2>&1
}

seal() {          # seal FOLDER FILE
  tar -czf - -C "$1" . | gpg --batch --quiet --yes --symmetric --cipher-algo AES256 \
    --passphrase-fd 3 --output "$2" 3<<< "$KEY" 2> /dev/null
}

unseal() {        # unseal FILE FOLDER
  mkdir -p "$2"
  gpg --batch --quiet --decrypt --passphrase-fd 3 "$1" 3<<< "$KEY" 2> /dev/null | tar -xzf - -C "$2" 2> /dev/null
}

case "$1" in
fetch)
  # Recorded matches are large and not needed here.
  content_git clone --filter=blob:none --no-checkout --depth 1 --branch "$CONTENT_REF" \
      "https://github.com/$CONTENT_REPO" content \
    || { echo "Could not fetch the content: check CONTENT_TOKEN and CONTENT_REF."; exit 1; }
  content_git -C content sparse-checkout set clubs2026 tools
  content_git -C content checkout
  echo "Content fetched." ;;
play)
  mkdir -p out sealed
  command=(); [ "$TOOL" = calibrate_clubs ] && command=(play)
  status=0
  python "content/tools/$TOOL.py" "${command[@]}" "${args[@]}" --part "$PART/$PARTS" --out "out/$PART" \
    > out/log.txt 2>&1 || status=$?
  [ $status = 0 ] && rm out/log.txt || mv out/log.txt "out/log-$PART.txt"
  seal out "sealed/part-$PART.gpg"
  [ $status = 0 ] && echo "Part $PART of $PARTS played." \
    || { echo "Part $PART failed. Its log is in the results of the content repository."; exit 1; } ;;
report)
  mkdir -p sealed parts result
  for file in $(find sealed -name '*.gpg'); do
    unseal "$file" "parts/$(basename "$file" .gpg)" || echo "One part could not be opened."
  done
  status=0
  {
    if find parts -name games.jsonl | grep -q .; then
      find parts -name games.jsonl -exec cat {} + > result/games.jsonl
      python content/tools/calibrate_clubs.py fit --out result
    else
      python content/tools/season_check.py --join parts --out result
    fi
  } > result/log.txt 2>&1 || status=$?
  find parts -name 'log-*.txt' -exec cp {} result/ \;
  rm -f result/games.jsonl
  printf 'engine: %s\ncontent: %s\ntool: %s %s\nrun: %s\nstatus: %s\n' "$GITHUB_SHA" \
    "$(git -C content rev-parse HEAD)" "$TOOL" "$ARGS" "$GITHUB_RUN_ID" "$status" > result/run.txt
  branch="results/${GITHUB_REF_NAME#sim/}"
  git init -q result
  git -C result add -A
  git -C result -c user.name="Simulate" -c user.email="actions@users.noreply.github.com" commit -qm "Results of run $GITHUB_RUN_ID" > /dev/null
  content_git -C result push --force "https://github.com/$CONTENT_REPO" "HEAD:refs/heads/$branch" \
    || { echo "Could not write the results: CONTENT_TOKEN needs read and write access to contents."; exit 1; }
  echo "Results written to the content repository."
  [ $status = 0 ] || { echo "The report failed; its log is there."; exit 1; } ;;
esac

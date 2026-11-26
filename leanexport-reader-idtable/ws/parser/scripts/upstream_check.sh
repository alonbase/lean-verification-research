#!/bin/bash
# Check current upstream lean4 for conflicting or equivalent work (read-only: git fetch and GitHub search).
# PART=git (in the shell that has the lean4 clone) or PART=gh (any shell with an authenticated GitHub CLI).
set -u
PATCH=${PATCH:-}; REPO=${REPO:-$HOME/rhwork/lean4}; BASE=451d44ed52
PART=${PART:?set PART=git or PART=gh}
echo "date: $(date -u +%FT%TZ)  part: $PART"
if [ $PART = git ]; then
git -C $REPO fetch -q origin master && M=$(git -C $REPO rev-parse FETCH_HEAD)
echo "upstream master: $M ($(git -C $REPO log -1 --format=%cI $M))"
echo "commits since $BASE touching src/LeanExport, src/LeanChecker.lean, Lake/CLI/Check.lean:"
git -C $REPO log --oneline $BASE..$M -- src/LeanExport src/LeanChecker.lean src/lake/Lake/CLI/Check.lean | sed 's/^/  /'; echo "  (end)"
echo "src/LeanExport/Parse.lean changed since $BASE: $(git -C $REPO diff --quiet $BASE $M -- src/LeanExport/Parse.lean && echo no || echo YES)"
T=$(mktemp -d); git -C $REPO worktree add -q --detach $T $M
(cd $T && git apply --check "$PATCH" && echo "patch applies cleanly to upstream master $M"); git -C $REPO worktree remove --force $T
fi
if [ $PART = gh ]; then
T=$(mktemp -d)
gh pr list --repo leanprover/lean4 --state open --limit 3000 --json number --jq '.[].number' > $T/nums
echo "lean4: all $(wc -l < $T/nums) open PRs enumerated; files of each checked for src/LeanExport, src/LeanChecker, Lake/CLI/Check:"
xargs -P 8 -I{} sh -c 'f=$(gh api --paginate "repos/leanprover/lean4/pulls/{}/files?per_page=100" --jq ".[].filename" 2>/dev/null) && echo "{} ok" >> '$T'/status || echo "{} FAILED" >> '$T'/status; printf "%s\n" "$f" | grep -E "LeanExport|LeanChecker|Lake/CLI/Check" | sed "s|^|{} |"' < $T/nums > $T/hits
echo "  files fetched: $(grep -c ' ok' $T/status) ok, $(grep -c FAILED $T/status) failed $(grep FAILED $T/status | cut -d' ' -f1 | tr '\n' ' ')"
for n in $(cut -d' ' -f1 $T/hits | sort -un); do
  echo "  #$n $(gh api repos/leanprover/lean4/pulls/$n --jq '.title+" (updated "+.updated_at[0:10]+")"'): $(grep "^$n " $T/hits | cut -d' ' -f2 | tr '\n' ' ')"
  if grep -q "^$n src/LeanExport/Parse.lean" $T/hits; then
    echo "    its Parse.lean diff mentions nameMap/levelMap/exprMap/State: $(gh api "repos/leanprover/lean4/pulls/$n/files?per_page=100" --jq '.[]|select(.filename=="src/LeanExport/Parse.lean")|.patch' | grep -cE 'nameMap|levelMap|exprMap|structure State') lines"
  fi
done
echo "lean4export (standalone; reader in Export/Parse.lean): open PRs and whether they touch it:"
for n in $(gh pr list --repo leanprover/lean4export --state open --json number --jq '.[].number'); do
  pf=$(gh api "repos/leanprover/lean4export/pulls/$n/files?per_page=100" --jq '.[].filename' | tr '\n' ' ')
  m=$(gh api "repos/leanprover/lean4export/pulls/$n/files?per_page=100" --jq '.[]|select(.filename=="Export/Parse.lean")|.patch' | grep -cE 'nameMap|levelMap|exprMap|structure State|HashMap Nat')
  echo "  #$n $(gh api repos/leanprover/lean4export/pulls/$n --jq '.title'): files: $pf| reader-table lines: $m"
done
echo "  latest lean4export commit: $(gh api 'repos/leanprover/lean4export/commits?per_page=1' --jq '.[0]|.sha[0:10]+" "+.commit.committer.date[0:10]+" "+(.commit.message|split("\n")[0])')"
echo "issues and PRs matching reader-memory terms (lean4):"
for q in "LeanExport Parse" "leanchecker memory" parseStream IdTable "export reader memory" "from-export memory" "HashMap Nat Expr"; do
  echo "  '$q': $(gh search issues --repo leanprover/lean4 "$q" --limit 10 --json number,state --jq '[.[]|"#\(.number) \(.state)"]|join(", ")') | PRs: $(gh search prs --repo leanprover/lean4 "$q" --limit 10 --json number,state --jq '[.[]|"#\(.number) \(.state)"]|join(", ")')"
done
fi
if [ $PART = git ]; then
for pr in 15656 16595; do
  git -C $REPO fetch -q origin pull/$pr/head:refs/review/pr$pr && T=$(mktemp -d) && git -C $REPO worktree add -q --detach $T refs/review/pr$pr
  (cd $T && git apply --check "$PATCH" && echo "patch also applies cleanly on top of #$pr head $(git rev-parse --short HEAD)"; echo "  #$pr hunks in Parse.lean: $(git -C $T diff $(git -C $T merge-base HEAD $M) HEAD -- src/LeanExport/Parse.lean | grep '^@@' | cut -d' ' -f2-3 | tr '\n' ' ')")
  git -C $REPO worktree remove --force $T; git -C $REPO update-ref -d refs/review/pr$pr
done
fi
[ $PART = git ] && echo "this patch's hunks in Parse.lean: $(grep '^@@' "$PATCH" | head -5 | cut -d' ' -f2-3 | tr '\n' ' ')"

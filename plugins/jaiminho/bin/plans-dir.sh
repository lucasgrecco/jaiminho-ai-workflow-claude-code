#!/usr/bin/env bash
# Usage: bash plans-dir.sh [dir]
#
# Resolves the jaiminho plans dir of the git checkout that contains <dir> (default: the
# current directory). Every jaiminho skill, the doctor and the SessionStart hook use this one
# rule, so it lives here and nowhere else:
#
#   ROOT is the top level of the current checkout.
#   MAIN is the parent of the git common dir when that ends in /.git, otherwise ROOT.
#   The plans dir is the first that exists of MAIN/.ai_plans, MAIN/.ai_plan and, only inside a
#   linked worktree (ROOT differs from MAIN), ROOT/.ai_plans, ROOT/.ai_plan.
#   When none exists it is MAIN/.ai_plans, to be created there. A plans dir is never renamed.
#
# A linked worktree of a repository made with --separate-git-dir has a common dir that does not
# end in /.git, and git records no path to that repository's main checkout. Then MAIN is
# core.worktree of the common dir when it is set and exists, otherwise ROOT (main_known=no).
#
# One plans dir therefore serves every worktree of the repository. Read-only: it runs git
# rev-parse and git config, and tests for directories. Output, one key=value per line:
#   root=<ROOT>
#   main=<MAIN>
#   linked=yes|no        yes when the current checkout is a linked worktree
#   main_known=yes|no    no: a linked worktree whose main checkout git cannot name; MAIN is ROOT
#   plans_dir=<absolute path of the plans dir>
#   name=.ai_plans|.ai_plan
#   checkout=<the checkout that holds the plans dir: MAIN, or ROOT for a worktree-local one>
#   exists=yes|no        no: nothing exists yet; plans_dir is where it is to be created
#   adapter=<plans_dir>/PROJECT.md
#   shadowed=<path>|none a worktree-local plans dir that is not used because MAIN has one
# Exit 0 on success, 1 with one line on stderr when <dir> is not inside a git work tree or git
# prints something that is not an absolute path of an existing directory.
set -u
unset CDPATH

dir=${1:-.}
fail() { echo "plans-dir: $*" >&2; exit 1; }
[ -d "$dir" ] || fail "$dir is not a directory"

# One value per call: in a combined call a missing value would shift the lines that follow.
rp() { git -C "$dir" rev-parse --path-format=absolute "$1" 2>/dev/null; }
abs_dir() { case $1 in /*) [ -d "$1" ] ;; *) false ;; esac; }
same() { [ "$(cd "$1" && pwd -P)" = "$(cd "$2" && pwd -P)" ]; }

root=$(rp --show-toplevel) || fail "$dir is not inside a git work tree"
abs_dir "$root" || fail "git printed '$root' as the top level of $dir, not an absolute path of an existing directory"
common=$(rp --git-common-dir) || fail "cannot read the git common dir of $dir"
abs_dir "$common" || fail "git printed '$common' as the common dir of $dir, not an absolute path of an existing directory"
gitdir=$(rp --git-dir) || fail "cannot read the git dir of $dir"
abs_dir "$gitdir" || fail "git printed '$gitdir' as the git dir of $dir, not an absolute path of an existing directory"

linked=no
same "$gitdir" "$common" || linked=yes

main_known=yes
case $common in
  */.git) main=${common%/.git} ;;
  *)
    main=$root
    if [ "$linked" = yes ]; then
      # Linked worktree of a separate-git-dir repository: git knows no main checkout path
      # unless core.worktree is set.
      wt=$(git --git-dir="$common" config --get core.worktree 2>/dev/null) || wt=''
      case $wt in /*|'') ;; *) wt="$common/$wt" ;; esac
      if [ -n "$wt" ] && [ -d "$wt" ]; then
        main=$(cd "$wt" && pwd)
      else
        main_known=no
      fi
    fi
    ;;
esac
abs_dir "$main" || fail "the main checkout '$main' of $dir is not an existing directory"

plans='' checkout='' shadowed=none
for c in "$main/.ai_plans" "$main/.ai_plan"; do
  if [ -d "$c" ]; then plans=$c; checkout=$main; break; fi
done
if [ "$linked" = yes ] && ! same "$main" "$root"; then
  for c in "$root/.ai_plans" "$root/.ai_plan"; do
    [ -d "$c" ] || continue
    if [ -z "$plans" ]; then
      plans=$c; checkout=$root
    elif ! same "$c" "$plans"; then
      shadowed=$c  # a link to the main checkout's plans dir is the same dir, not a shadow
    fi
    break
  done
fi
exists=yes
if [ -z "$plans" ]; then
  plans=$main/.ai_plans checkout=$main exists=no
fi

printf 'root=%s\nmain=%s\nlinked=%s\nmain_known=%s\nplans_dir=%s\nname=%s\ncheckout=%s\nexists=%s\nadapter=%s\nshadowed=%s\n' \
  "$root" "$main" "$linked" "$main_known" "$plans" "${plans##*/}" "$checkout" "$exists" "$plans/PROJECT.md" "$shadowed"

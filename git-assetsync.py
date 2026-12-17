#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT-0
# Copyright (c) 2026 Stefan Sichler - https://github.com/stsichler/git-assetsync
# Developed together with Claude (Anthropic).
#
# Found this file in your repository? It was probably copied there. Run it
# with --help, or see the manual linked at the end of the following text.
"""
git-assetsync - keep files in sync with release assets of other projects.

A repository lists its synced files and directories in .git-assetsync at
its root (git-config format, like .gitmodules), each taken from release
assets of a project on GitHub or GitLab:

    [source "owner/tool"]      ; a project (one per URL), like a remote
        url = https://github.com/owner/tool
        type = github          ; optional: github or gitlab, for hosts other
                               ; than github.com, gitlab.com and gitlab.*
    [file "bin/tool.bin"]
        source = owner/tool
        release = tool-*           ; optional: the newest release (by date)
                                   ; whose tag matches; an exact tag pins
                                   ; the file to that release; without: the
                                   ; latest release
        prerelease = true          ; optional: prereleases (GitLab: upcoming
                                   ; releases) count too
        asset = 'tool-*-linux.bin' ; optional: the assets (globs, quoted as in
                                   ; a shell: '*.zip' '*.hex' - any may
                                   ; match); without: all - a file needs
                                   ; exactly one file in the end
        exclude-asset = '*.sha256' ; optional: but not these (globs)
        synced = <tag of the release the file comes from>
        digest = sha256:<hash of that asset; of several: over all>
        assetid = sha256:<...>     ; only without digests from the platform:
                                   ; which upload it was (id, URL, size)
        blob = <id of the file as committed>
        mode = 100755              ; its mode as the filter gave it: 100644,
                                   ; or 100755 (executable)
    [dir "third_party/zlib"]       ; files of a directory (others may be there)
        source = madler/zlib
        asset = 'zlib-*.tar.gz'    ; the assets (glob; '*': all; without: none,
                                   ; read as '*' if sourcecode is missing too)
        sourcecode = tar.gz        ; optional: the source code archive too
        filter = zlib-headers      ; optional: the filter applied to the assets
        synced = ...; digest = ...; filterhash = <of the filter>
        tree = <id of the directory as committed>
    [filter "zlib-headers"]        ; a filter: its steps, in this order
        step = extract
        step = strip 1
        step = include '*.h' LICENSE

An entry records what the committed file (directory) comes from, so the
local state is known offline; only the check for new releases asks the
platform. It must stay exactly what its release gives: pull refuses local
modifications; restore brings back what the release gave, pull --overwrite
updates anyway. In a directory only the files the release gave count:
files of others there are left alone (one in the way of a new file of the
release only goes with --overwrite - unless it is that file).

Filter steps (no code is run): extract [PATTERN...] (unpack the matching
files, default all, which must be archives: zip, tar, tar.gz/bz2/xz,
.gz/.bz2/.xz, and 7z with an external 7-Zip - 7zz/7z on the PATH or
ASSETSYNC_7Z; unsafe members - paths outside, links, names invalid on
Windows - are refused), subdir PATH (only that directory, as the root),
strip N (N leading directories off; files with fewer are left out),
include / exclude PATTERN... (only /
not the files matching any of them; gitignore-like), move / copy PATTERN
TARGET (what matches - a file, or a directory with all below it - goes
into TARGET/ under its name, else to the path TARGET with {path} {dir}
{parent} {name} {stem} {ext}), apply PATTERN NAME (the filter NAME on the
matching files only), executable PATTERN... (the matching files become
executable - assets themselves never are), eol PATTERN lf|crlf|native
(line endings of the matching text files; binary ones stay, as for git's
text=auto; native: CRLF on Windows, else LF), changelog PATTERN... (reads
only: the text of the
matching files goes with the release notes into pull's commit message,
shortened like them), convert PATTERN TARGET COMMAND (each matching file:
{in} -> {out}, which replaces it at TARGET; TARGET/: {out} a directory),
run PATTERN COMMAND ({in} a directory with the matching files, '*' for
all; {out} one for the result, which replaces them).
A step whose pattern matches no files changes no file (include and
subdir then leave none); a filter that leaves no files at all is an
error, and so are results that would replace each other.
Commands run with sh -c (ASSETSYNC_SH; on Windows Git's sh) in a working
directory where {in} and {out} are short relative names (fw.bin, fw.c),
so results are the same everywhere; {root} is the repository's root (for
scripts: {root}/tools/x.py). Placeholders are filled in quoted, also as
ASSETSYNC_* variables. Commands run only in filters trusted in this
repository (see trust; CI: ASSETSYNC_TRUST=all). Filters are named; the
steps come from the options of filter add / set, in the order given. Downloads are kept in a cache (ASSETSYNC_CACHE; default
~/.cache/git-assetsync, %LOCALAPPDATA%\\git-assetsync; see cache).

Commands (run inside the repository; without a command: status). PATH may
be a file or a directory (= all entries below it), with * ? [ a pattern
as in the shell, '**/' for any depth (the entries and files of directory
entries it matches); a file of a directory entry limits diff, difftool,
verify and restore to it (pull, rm, unlink and set with changes refuse
it). Options follow the command. No command commits: they change the working tree and stage, and
you commit - add and pull with a proposed message (like git merge
--squash: added to .git/SQUASH_MSG, which a plain `git commit` offers; a
copy of it all in .git/ASSETSYNC_MSG). HEAD, the index and the working
tree each have their .git-assetsync, and an entry there describes the
files there; a command stages only what it changes in it (pull and add
an entry with its files, [source] and filters), other changes - also
what -W wrote - stay unstaged. -n
(--dry-run), with the commands
that stage or delete files (not restore, edit, hooks): done as without -
downloaded, filtered, checked -, only nothing written (a filter trusted
on the terminal: only for this run).

Basic commands - what you need day to day:

    status [PATH...]            state of the entries like `git status`: new
                                releases (or another filter) to pull, entries
                                not synced yet, local modifications, missing
                                files (what an entry got, gone - deleted,
                                committed or not, in a directory any one of
                                them: restore gets it back)
        -s, --short             short format, three columns: upstream (P
                                pending, N new, E error), index (what a
                                commit takes, against HEAD) and working
                                tree (against the index): A new entry, U
                                updated (allowed), M modified, D missing
                                (both NOT ALLOWED)
        -v, --verbose           also list all files with their sources
        --exit-code             exit 1 if something is to pull or a file is
                                modified or missing
        --no-fetch              don't ask the platform for new releases

    pull PATH... | --all        update the files (directories) to the selected
                                release and stage them (like `git merge
                                --squash`); a plain `git commit` offers the
                                proposed message (via .git/SQUASH_MSG),
                                naming each release
                                (with its release notes and those of skipped
                                releases, shortened: assetsync.notesLines per
                                release, default 20, assetsync.notesTotalLines
                                in all, default 60); refused
                                if modified (committed or not) or missing
                                (also with --overwrite: restore gets it
                                back; not files of a directory the release
                                dropped too); an entry not synced yet is
                                taken as add would; in a directory its files are
                                replaced or deleted, files of others stay
        --all                   all files with something to pull (missing
                                ones left out)
        --release TAG|PATTERN   this release instead of the selected one (a
                                pattern: the newest matching), once: the
                                selection stays, status shows the selected
                                one as pending (to stay: set --release); also
                                with --all; prereleases only if the entry
                                takes them, a tag also if it is one
        --overwrite             discard local modifications
        -W, --worktree          files and entry in the working tree only,
                                nothing staged (to try a newer version;
                                git add PATH .git-assetsync stages it,
                                restore PATH goes back)
        -v, --verbose           first name where each entry comes from: its
                                asset(s), source, release selection, filter,
                                the release synced (as status -v)
        -n, --dry-run           only report what would happen: done as
                                without (downloaded, filtered), only
                                nothing written; the subject of the commit
                                message, for a directory its files (added,
                                removed, changed)

    diff [PATH...] [-- OPTS]    local modifications: what the release gave
                                (synced) -> working tree; as one `git diff`
                                (pager, colors; OPTS such as --stat go to it)
        --upstream              what pull would bring (synced -> what the
                                selected release gives now, filtered)
        --release TAG|PATTERN   with --upstream: what pull --release would
                                bring (as with pull: replace `pull` by
                                `diff --upstream` to see what it would do)
        --cached, --staged      the index instead of the working tree
                                (against the base of the entry staged)
        --exit-code             exit 1 if there are differences (as git diff)
        --quiet                 show nothing, exit 1 if there are differences

    difftool [PATH...] [-- OPTS]  the same in the difftool (diff.tool), file by
                                file (asks before each, like git difftool); OPTS go
                                to `git difftool` (e.g. -t meld); the working
                                file itself is passed, the other sides as
                                temporary copies
        --upstream, --release, --cached  as for diff
        -d, --dir-diff          all files at once, as two directories (e.g. a
                                directory entry in Meld; temporary copies)
        -y, --no-prompt         don't ask before each file
        --prompt                ask (the default, unless difftool.prompt is
                                false); the last of -y and --prompt counts

    restore PATH...             like `git restore`, from the layer below:
                                the files as the release gave them to the
                                entry there, and the entry synced as there
                                (its selection stays); other files of the
                                release go (an entry not there: with its
                                files); offline, without pulling
        -S, --staged            restore the index (from HEAD) instead of the
                                working tree (from the index)
        -W, --worktree          restore the working tree (the default; with
                                -S: both, from HEAD)

    add SOURCE PATH             take the file PATH from an asset of the
                                release SOURCE selects - or with PATH/ (or
                                an existing directory) the files of a
                                directory, next to files there; SOURCE: the
                                name of a [source], or a URL (owner/repo:
                                github.com) - the source with that URL, else
                                a new one named 'owner/repo' (a number
                                appended if taken); first the source, then
                                the path, as for git submodule add and
                                source map;
                                PATH and .git-assetsync are staged like `git
                                add` - a plain `git commit` offers the
                                proposed message; like cp, no directory is
                                made: the one PATH goes into must exist (a
                                directory PATH/ itself may be new)
        --asset PATTERN         the assets matching the glob (repeat for
                                more; default: '*', all); a file needs
                                exactly one file in the end: one asset, or
                                a filter that leaves one
        --no-asset              no uploaded assets (with --sourcecode)
        --exclude-asset PATTERN  but not those matching the glob (repeat
                                for more), e.g. '*.sha256'
        --sourcecode FORMAT     the release's source code archive (zip,
                                tar.gz; GitLab also tar.bz2, tar) as an
                                asset REPO-TAG.FORMAT, besides the assets
                                (none matching: no error; only it:
                                --no-asset)
        --filter NAME           the filter to apply to the assets
        --release TAG|PATTERN   release to take (exact tag: pinned) or the
                                newest one matching (default: the latest)
        --prerelease            prereleases count too (with a pattern, or
                                instead of the latest)
        --type github|gitlab    platform of the URL's host, for a new source
                                (default: derived from it: github.com,
                                gitlab.com, gitlab.*)
        --force                 replace an existing entry (unless modified;
                                a file stays a file, a directory a directory)
        --overwrite             replace an existing file, or files in an
                                existing directory (they become the
                                entry's), or local modifications of an
                                entry replaced with --force
        -W, --worktree          file (directory) and entry in the working
                                tree only, nothing staged
        -n, --dry-run           only show what would be done

    rm PATH...                  remove entries and their files, staged (like
                                `git rm`; refused with uncommitted changes
                                unless -f; in a directory, files of others
                                stay)
        -f, --force             remove them anyway (the changes are lost)
        -n, --dry-run           only show what would be removed
    unlink PATH...              remove entries (the files are kept); also
                                broken ones, by their name
        -n, --dry-run           only show what would be done
    mv OLD NEW                  move a file or directory (git mv), keeping its
                                entry; a directory with entries in it moves
                                with all of them; as git mv, the directory
                                NEW goes into must exist (NEW/: NEW itself)
        -n, --dry-run           only show what would be done

Advanced commands - change entries, sources and filters; set up:

    set PATH... OPTIONS         change entries: only .git-assetsync is
                                staged; pending until pull (pull -n shows
                                what it would do)
    set PATH...                 show each entry as the set command that
                                gives it, every option written out: run
                                again, it changes nothing; a template for
                                other entries (POSIX shell quoting)
    set --list                  the same for all entries
        --source URL|SOURCE     take the files from another project (a fork,
                                moved) or [source], as for add (--type: of a
                                new one)
        --release TAG|PATTERN, --latest, --prerelease, --no-prerelease
                                another release selection
        --asset PATTERN, --no-asset  other assets (repeat for more; '*': all;
                                --no-asset: none, only with sourcecode)
        --exclude-asset PATTERN, --no-exclude-asset  assets left out, or none
        --sourcecode FORMAT, --no-sourcecode  the source code archive, or not
        --filter NAME, --no-filter  another filter, or none
        -W, --worktree          in the working tree only, nothing staged
                                (with pull -W: a whole try)
        -n, --dry-run           only show what would change

    releases [PATH...]          per entry (default: all) the releases its
                                release selection lets it take, newest
                                first, marked as by source releases
        -v, --verbose           also the description of each release, in full
        --assets                also the assets the entry takes
        --max-count N, --all    the newest N releases (default 10; 0: none),
                                or all

    edit                        open .git-assetsync in the editor (like `git
                                config --edit`), then check it (warnings
                                about gaps) and stage what changed (a merge
                                conflict: resolved, the whole file); for
                                usual changes
                                set, source, filter, unlink and mv are safer
        -W, --worktree          nothing staged

    source                      list the [source]s (-v: with URL, type and
                                file count)
    source rename OLD NEW       rename a [source] and all references to it
    source set NAME OPTIONS     change a [source] (only .git-assetsync is
                                staged; pull updates and stages the files)
        --url URL               another URL, e.g. after the project moved
        --type github|gitlab, --no-type  platform of the host, or derived
                                from it
    source set NAME             show it as the source set command that
                                gives it
    source set --list           the same for all sources
        -W, --worktree          (rename, set) in the working tree only
        -n, --dry-run           (rename, set) only show what would change
    source map [URL|SOURCE [DIR]]
                                take the releases of a source from the local
                                folder DIR instead (local development and
                                tests; never committed): one subdirectory
                                per release, named like its tag, with the
                                assets; newest = newest file date (see
                                --sort). Without DIR: list the mappings
        --flat                  DIR holds the assets of all releases as files;
                                a file belongs to the release named like it
                                without its extension (.tar.gz etc. count as
                                one): rel1.7z, rel1.xml -> release rel1
        --pattern PATTERN       only the subdirectories (--flat: files)
                                matching it, e.g. 'tool-*': several sources
                                can share a folder
        --sort date|name        which release is newest: the one with the
                                newest files (default), or the greatest name
                                (rel20261022; compared character by character)
        --global                for all repositories (default: this one)
        --unset                 remove the mapping
    source releases URL|SOURCE  list the releases, newest first, marked:
                                latest, prerelease (GitLab: upcoming),
                                selected by which entries (no drafts); also
                                outside a repository (with a URL)
        -v, --verbose           also the description of each release, in full
        --assets                also list the assets, with their sizes
        --max-count N, --all    the newest N releases (default 10; 0: none;
                                the last line says how many more), or all
        --release TAG|PATTERN   only the releases whose tag matches
        --type github|gitlab    platform of the URL's host

    filter                      list the filters (and who uses them)
    filter show NAME            the steps of a filter
    filter test NAME FILE...    apply a filter to local files (as if they were
                                the assets; a directory: its files), show
                                what each step did and list the result;
                                the filter as the working tree has it;
                                nothing else changes
        --source SOURCE         instead: the assets of its release (with
                                --release, --prerelease, --type as for add;
                                --asset / --exclude-asset PATTERN: only /
                                not the matching ones; --no-asset;
                                --sourcecode FORMAT as for add)
        -o, --output DIR        write the result to DIR (new or empty)
    filter add NAME STEP-OPTIONS...  define a new filter; the steps in the
                                order given:
        --extract [PATTERN...], --subdir PATH, --strip N, --include PATTERN...,
        --exclude PATTERN..., --move PATTERN TARGET, --copy PATTERN TARGET,
        --apply PATTERN NAME, --executable PATTERN..., --eol PATTERN MODE,
        --changelog PATTERN...,
        --convert PATTERN TARGET COMMAND, --run PATTERN COMMAND
                                (each option one step)
    filter set NAME STEP-OPTIONS...  replace the steps of a filter
    filter set NAME             show it as the filter set command that
                                gives it
    filter set --list           the same for all filters
    filter rename OLD NEW       rename a filter, also where it is used
    filter remove NAME          remove a filter nothing uses
        -W, --worktree          (add, set, rename, remove) in the working
                                tree only, nothing staged
        -n, --dry-run           (add, set, rename, remove) only show what
                                would change
    filter trust                list the filters that run commands, with their
                                state (trusted, not trusted, changed since
                                trusted) and the scripts they run; asks on a
                                terminal
    filter trust NAME... | --all  trust these filters (all), as they are now
                                - in .git/config, never committed
        --revoke                no longer trust them

    verify [PATH...]            filter the assets each entry was synced with
                                again and compare with the recorded base:
                                are the entries reproducible, as the working
                                tree has them (a clean checkout: the
                                committed state)? (exit 1 if not); working
                                tree, index and branches
                                stay - only a missing base of a directory is
                                kept in this clone
        -v, --verbose           first name where each entry comes from (as
                                status -v)

    cache                       the download cache: where, how big, the limits
    cache list                  its files, most recently used first
    cache prune                 remove what wasn't used for 90 days (or as
                                configured: assetsync.cacheMaxAge DAYS,
                                assetsync.cacheMaxSize SIZE; 0/off: none) -
                                also done automatically after a download, at
                                most once a day
        --older-than DAYS, --max-size SIZE  other limits (SIZE: 500M, 2G; 0
                                or off: none, as in the configuration)
        -n, --dry-run           only show what would be removed
    cache clear [-n]            remove everything
    cache dir                   print its directory (e.g. for CI caching)

    hooks                       the state of the pre-commit/pre-push hooks
                                (installed, outdated, not installed, a hook
                                of another tool without our lines)
    hooks install               install the hooks (or update them; a
                                post-merge hook of older versions is
                                removed). pre-commit warns if a commit
                                takes errors of the registry, modified or
                                missing files of an entry (offline):
                                assetsync.commitCheck = warn | error
                                (refuses the commit) | off. pre-push warns
                                if a pushed entry's release isn't on the
                                platform with these assets (e.g. from a
                                local folder): assetsync.pushCheck, the
                                same values
        --force                 add our lines to existing hooks of other
                                tools, right after the #! line (default:
                                show the lines to add)
    hooks uninstall             remove them again (only our lines from hooks
                                of other tools)
    hook pre-commit|pre-push    what the installed hooks run (not for you)

    Common options:
        --color[=WHEN], --no-color  always, never or auto (default)
        --remote                ignore mappings (source map) this once, use
                                the upstream URL (status, pull, diff,
                                difftool, add, verify, releases, source
                                releases, filter test)

Exit codes: 0 ok, 1 something to do (status --exit-code, diff, verify), 2 error, 141
output into a pipe closed early (| head; a command that changes something
finishes its work first).

Content that restore, rm -f or --overwrite discard - not committed, nor
staged where the index stays - is kept as a Git object first: "discarded:
PATH (git show ID to get it back)"; git gc removes it after a while. Where
the index goes too, a staged version neither committed nor in the working
tree is named as well ("PATH, as staged").

Files stored in Git LFS and line-ending conversions are handled: a file
is recorded as `git add` stores it. Output is colored like git's
(color.assetsync / color.ui, --color, NO_COLOR).

GitHub is accessed through the GitHub CLI (`gh api`, logged in with `gh
auth login` or GH_TOKEN), GitLab through the GitLab CLI (`glab api`,
`glab auth login` or GITLAB_TOKEN); ASSETSYNC_GH / ASSETSYNC_GLAB set
other commands for them. Without the CLI, the API is asked directly,
with GH_TOKEN / GITHUB_TOKEN (github.com), GITLAB_TOKEN /
GITLAB_ACCESS_TOKEN (gitlab.com; other hosts: GH_ENTERPRISE_TOKEN for
GH_HOST, the GitLab token for GITLAB_HOST), or without a token (public
projects only).

Requires Python >= 3.8 and Git >= 2.28 (git-lfs for LFS files, 7-Zip for
7z archives).
Works on Linux, macOS and Windows.
Manual: https://github.com/stsichler/git-assetsync/blob/main/MANUAL.md
"""

import argparse
import bz2
import codecs
import fnmatch
import functools
import gzip
import hashlib
import json
import lzma
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time
import zipfile
import zlib
from collections import Counter
from contextlib import ExitStack, contextmanager, nullcontext
from collections import namedtuple
from dataclasses import dataclass, field, replace as dc_replace
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from typing import Any, Optional
from urllib.parse import quote, unquote, urlparse

__version__ = "0.32.1"
REGISTRY = ".git-assetsync"
REGISTRY_STAGED = (f'{REGISTRY} staged (use "git assetsync status" to see what changes, '
                   '"git assetsync pull <file>..." to update)')
# after set, filter set, source set: pull applies the change (see pending_note)
REGISTRY_PENDING_HINT = ('use "git assetsync {pull} -n <path>..." to see what it would do, '
                         '"git assetsync diff --upstream <path>..." the differences')
EXIT_OK, EXIT_PENDING, EXIT_ERROR = 0, 1, 2
EXIT_PIPE = 141           # output into a closed pipe: like a program ended by SIGPIPE, as git
EXIT_REFUSED = 3          # hooks: refuse the commit or push (assetsync.commitCheck/pushCheck = error)
HOOK_MARKER = "git-assetsync"
# What the installed hooks run - {name: (comment, commands)}, an interface, so
# that later versions need no reinstall. Only EXIT_REFUSED blocks a commit or
# push; any other failure (e.g. git-assetsync not installed) never does.
# pre-push: the pushed refs on stdin are kept for the commands after these
# lines (e.g. git lfs pre-push; empty: nothing, so they get EOF, not a blank
# line); git always passes arguments, run by hand there is nothing to read.
# Names as in git-filesync's hook, so both blocks can follow each other in one
# hook.
HOOKS = {
    "pre-commit": (
        "checks that a commit's synced files are consistent; refuses the commit only "
        "with assetsync.commitCheck = error",
        f'git assetsync hook pre-commit </dev/null || [ $? -ne {EXIT_REFUSED} ] || exit 1'),
    "pre-push": (
        "checks that the releases of a push are published; refuses the push only with "
        "assetsync.pushCheck = error",
        "\n".join([
            'git_assetsync_refs=$([ $# -eq 0 ] || cat)',
            f'''printf '%s\\n' "$git_assetsync_refs" | git assetsync hook pre-push "$@" || '''
            f'[ $? -ne {EXIT_REFUSED} ] || exit 1',
            '[ -z "$git_assetsync_refs" ] || exec <<git_assetsync_refs_end',
            '$git_assetsync_refs',
            'git_assetsync_refs_end'])),
}
# hooks of older versions: hooks install / uninstall remove our lines; their
# hook command still runs, does nothing (until the next hooks install)
OLD_HOOKS = ("post-merge",)
REGISTRY_HEADER = ("# git-assetsync: files and directories of this repository that are taken\n"
                   "# from release assets of other projects. Maintained by 'git assetsync';\n"
                   "# synced/digest/blob/tree record what each one comes from.\n")
# add warns about binary files at least this big that are not stored in LFS
LFS_HINT_SIZE = 1 << 20
# the subject of every proposed commit message starts with it: which commits
# came from git-assetsync (as git-filesync's '[filesync] ')
COMMIT_PREFIX = "[assetsync] "
# release notes in a commit message: at most this many lines of this length per
# release (assetsync.notesLines), this many in all (assetsync.notesTotalLines)
NOTES_LINES, NOTES_WIDTH, NOTES_TOTAL_LINES = 20, 200, 60
# the start of a file a changelog filter step reads (the rest isn't shown anyway)
CHANGELOG_MAX = 1 << 20
# releases skipped (or reverted) by a pull, listed in its commit message: at most
LIST_RELEASES = 10
# unpacking archives: at most this much and this many files (zip bombs)
MAX_EXTRACT_SIZE, MAX_EXTRACT_FILES = 2 << 30, 100000
# download cache: files unused for this many days are removed (assetsync.cacheMaxAge),
# automatically at most once a day; files used in the last minutes are never removed
CACHE_MAX_AGE, CACHE_PRUNE_EVERY, CACHE_GRACE = 90, 86400, 600


class FsError(Exception):
    pass


class NamedError(FsError):
    """An error whose message names its entry already: shown as it is."""


class MissingError(FsError):
    """pull: an entry missing files, refused."""


# --------------------------------------------------------------------------
# colors
# --------------------------------------------------------------------------

STYLES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33",
          "cyan": "36", "boldred": "1;31"}
_color = {"out": False, "err": False}


def color_wanted(mode, stream):
    """Colors on a stream? Decided like git: --color, NO_COLOR,
    color.assetsync/color.ui (never, always, auto - also true, the default:
    on a terminal that isn't dumb; Git for Windows takes no TERM as cygwin)."""
    if mode == "always":
        return True
    if mode == "never" or os.environ.get("NO_COLOR"):
        return False
    value = (config_get("color.assetsync") or config_get("color.ui") or "auto").lower()
    if value in ("always", "never") or not config_bool_text(value):
        return value == "always"
    term = os.environ.get("TERM", "cygwin" if os.name == "nt" else "dumb")
    return stream.isatty() and term != "dumb"


def color_mode(argv):
    """The --color mode in argv (--color alone already --color=always): the
    last --color=WHEN / --no-color, wherever it stands - also before an
    action (source --color=always releases), where argparse would let the
    action's default win."""
    mode = "auto"
    for a in argv:
        if a == "--":
            break
        if a == "--no-color":
            mode = "never"
        elif a.startswith("--color="):
            mode = a[len("--color="):]
    return mode


def setup_colors(mode):
    """Decide per stream like git: --color, NO_COLOR, color.assetsync/color.ui."""
    _color["out"], _color["err"] = color_wanted(mode, sys.stdout), color_wanted(mode, sys.stderr)
    if os.name == "nt" and (_color["out"] or _color["err"]):
        os.system("")          # enables ANSI escape processing in the Windows console


def paint(text, style, stream="out"):
    if not style or not _color[stream]:
        return text
    return f"\033[{STYLES[style]}m{text}\033[m"


def warn(msg):
    print(f"{paint('warning:', 'yellow', 'err')} {msg}", file=sys.stderr)


def error(msg):
    print(f"{paint('error:', 'boldred', 'err')} {msg}", file=sys.stderr)


# --------------------------------------------------------------------------
# git plumbing helpers
# --------------------------------------------------------------------------

_clean_env = None


def clean_env():
    """Environment without repository-local GIT_* variables.

    Hooks may run with GIT_DIR & co. set for this repository; other
    programs (gh) must not inherit them.
    """
    global _clean_env
    if _clean_env is None:
        p = subprocess.run(["git", "rev-parse", "--local-env-vars"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        names = set(p.stdout.decode().split()) if p.returncode == 0 else set()
        names |= {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX",
                  "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY"}
        _clean_env = {k: v for k, v in os.environ.items() if k not in names}
    return _clean_env


def git(args, cwd=None, data=None, check=True, env=None):
    p = subprocess.run(["git"] + [str(a) for a in args], cwd=cwd, input=data,
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace").strip()
        raise FsError(f"git {args[0]} failed: {err}")
    return p


def out(p):
    return p.stdout.decode("utf-8", "replace").strip()


_config = None


def config_list():
    """[(scope, key, value)] of git's configuration here - read once (one
    `git config --list`) instead of a git command per key; config_changed()
    after writing it. Keys as git lists them (section and name lower case);
    value None for a key without '= value'."""
    global _config
    if _config is None:
        p = git(["config", "--list", "--show-scope", "-z"], check=False)
        words = p.stdout.decode("utf-8", "replace").split("\0")
        _config = []
        for scope, item in zip(words[0::2], words[1::2]):
            key, has_val, val = item.partition("\n")
            _config.append((scope, key, val if has_val else None))
    return _config


def config_changed():
    global _config
    _config = None


def config_values(key, scope=None):
    """All values of a key (the last one counts), in the scope if given; a key
    without '= value' is 'true'."""
    sect, _, rest = key.partition(".")
    sub, dot, name = rest.rpartition(".")
    norm = f"{sect.lower()}.{sub}{dot}{name.lower()}"
    return ["true" if v is None else v for sc, k, v in config_list()
            if k == norm and scope in (None, sc)]


def config_get(key, default=""):
    values = config_values(key)
    return values[-1].strip() if values else default


def config_bool_text(value):
    """A boolean value as git reads it (empty: false)."""
    return value.strip().lower() not in ("false", "no", "off", "0", "")


def config_bool(key, default):
    values = config_values(key)
    return config_bool_text(values[-1]) if values else default


def ls_items(raw):
    """[(fields, path)] of the output of ls-tree -z / ls-files -s -z."""
    items = (item.partition("\t") for item in raw.decode("utf-8", "replace").split("\0"))
    return [(info.split(" "), path) for info, _, path in items if path]


def chunks(items, n=100):
    """items in lists of n - for git commands with paths on the command line."""
    items = list(items)
    return (items[i:i + n] for i in range(0, len(items), n))


def tree_path(path):
    """A path for ls-tree, which takes no pathspec magic: never read as such
    (a name starting with ':')."""
    return f"./{path}"


def lit(path):
    """Pathspec matching exactly this path: no wildcards, no magic. Not via
    GIT_LITERAL_PATHSPECS, which would leak into hooks run by `git commit`."""
    return f":(literal){path}"


def cmd_arg(path):
    """A path as pathspec argument in a git command shown to the user."""
    if re.search(r"[*?\[\\]|^:", path):
        path = lit(path)
    return path if re.fullmatch(r"[\w./@+-]+", path) else f'"{path}"'


def plural(n, word):
    """'1 file' / '2 files'."""
    return f"{n} {word}{'' if n == 1 else 's'}"


def is_true(value):
    return (value or "").lower() in ("true", "yes", "on", "1")


def norm_url(url):
    u = url.strip().rstrip("/")
    return u[:-4] if u.endswith(".git") else u


def repo_label(url):
    """'https://github.com/owner/repo' -> 'owner/repo'."""
    m = re.search(r"([^/:]+/[^/:]+?)(?:\.git)?/?$", url.strip())
    return m.group(1) if m else url


# --------------------------------------------------------------------------
# Git LFS
# --------------------------------------------------------------------------

LFS_HEADER = b"version https://git-lfs.github.com/spec/v1\n"


def lfs_pointer(data):
    """(sha256, size) if data is a Git LFS pointer, else None."""
    if len(data) < 1024 and data.startswith(LFS_HEADER):
        oid = re.search(rb"^oid sha256:([0-9a-f]{64})$", data, re.M)
        size = re.search(rb"^size (\d+)$", data, re.M)
        if oid and size:
            return oid.group(1).decode(), int(size.group(1))
    return None


def lfs_smudge(run, data, path, where):
    """Content behind an LFS pointer, via `git lfs smudge` in that repository
    (local LFS store first, then the repository's LFS server)."""
    p = run(["lfs", "smudge", "--", path], data=data, check=False)
    if p.returncode or lfs_pointer(p.stdout):
        msg = p.stderr.decode("utf-8", "replace").strip().splitlines()
        raise FsError(f"'{path}' is stored in Git LFS in {where}, but its content is not "
                      f"available ({msg[-1] if msg else 'is git-lfs installed?'})")
    return p.stdout


# --------------------------------------------------------------------------
# release platforms
# --------------------------------------------------------------------------

@dataclass
class Asset:
    name: str
    id: str
    size: Optional[int] = None
    digest: Optional[str] = None   # 'sha256:<hex>' if the platform reports it
    url: Optional[str] = None      # where to download it (GitLab: the link's URL)


@dataclass
class SourceArchive(Asset):
    """The source code archive of a release, made by the platform on
    request: id is the commit of the tag, path the API path to download it
    from; no digest, no size."""
    path: str = ""


@dataclass
class Release:
    tag: str                  # identifies the release (opaque string)
    title: str
    date: str                 # publication date, ISO 8601 (UTC)
    url: str                  # web page of the release
    prerelease: bool = False
    assets: list = field(default_factory=list)
    notes: str = ""           # description / changelog (Markdown)
    local: bool = False       # from a local folder (map), not published
    sort_key: str = ""        # a local folder sorted by name: the tag
    commit: str = ""          # commit of the tag, if the answer has it (GitLab)

    def __post_init__(self):
        # text of others, shown on terminals: no control characters (escape
        # sequences), line breaks and tabs stay
        self.title = re.sub(r"[\x00-\x1f\x7f-\x9f]", "?", self.title)
        self.notes = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "?", self.notes)

    @property
    def order(self):
        """What decides which release is newer: its date, or its name."""
        return self.sort_key or self.date


class NotFound(FsError):
    pass


def cli_command(var, default):
    """A platform CLI command: the environment variable var (split like a
    shell would, e.g. 'python3 fake_gh.py' for tests), else default if it
    is installed - else None: the API is asked directly."""
    if os.environ.get(TEST_API):
        return None
    cmd = shlex.split(os.environ.get(var, ""))
    return cmd or ([default] if shutil.which(default) else None)


# tests: ask $ASSETSYNC_TEST_API/<API URL without https://>, never the CLI
TEST_API = "ASSETSYNC_TEST_API"


def env_host(var):
    """The host an environment variable names (a host or a URL), lowercase."""
    value = os.environ.get(var, "").strip()
    return (urlparse(value if "://" in value else "//" + value).hostname or "") if value else ""


@functools.lru_cache(maxsize=None)
def http_opener():
    """urllib opener whose redirects keep the login only to the same
    scheme and host (GitHub redirects downloads to its storage)."""
    import urllib.request          # here: slow to import

    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            new = super().redirect_request(req, fp, code, msg, headers, newurl)
            if new and urlparse(newurl)[:2] != urlparse(req.full_url)[:2]:
                for name in ("Authorization", "Private-token"):
                    new.remove_header(name)
            return new

    return urllib.request.build_opener(Redirect)


def http_get(url, what, headers=(), dest=None):
    """GET url (headers: (name, value) pairs): the body, or with dest (an
    open file) written into it. HTTPError is passed on; other failures
    (network, connection lost) raise FsError '<what> failed: ...'."""
    import http.client
    from urllib.error import HTTPError, URLError    # here: slow to import
    from urllib.request import Request
    req = Request(url, headers={"User-Agent": f"git-assetsync/{__version__}"})
    for name, value in headers:
        req.add_header(name, value)
    try:
        with http_opener().open(req, timeout=60) as r:
            if dest is None:
                return r.read()
            shutil.copyfileobj(r, dest, 1 << 20)
            return b""
    except HTTPError:
        raise
    except (URLError, OSError, http.client.HTTPException) as e:
        reason = str(getattr(e, "reason", None) or e) or type(e).__name__
        hint = " (Python without CA certificates? On macOS run its 'Install " \
               "Certificates.command')" if "CERTIFICATE_VERIFY_FAILED" in reason else ""
        raise FsError(f"{what} failed: {reason}{hint}")


class Platform:
    """Releases of a project on a hosting platform. The platform's CLI (`gh
    api`, `glab api`) serves only as an authenticated HTTP client - it
    handles login, self-hosted instances and SSO; the REST semantics are
    ours, so the CLI's own output formats don't matter. Without the CLI,
    the API is asked directly (urllib), with a token from the variables the
    CLI reads, or anonymously. Subclasses give the API paths and turn the
    answers into Releases."""

    PER_PAGE = 100
    CLI = CLI_VAR = CLI_NAME = CLI_URL = KIND = ""
    SOURCE_FORMATS = ()       # formats of the source code archives
    # API paths, and a release from the API's answer: given by the subclasses
    project_path = list_path = latest_path = property(lambda self: "")

    def tag_path(self, tag):
        raise NotImplementedError

    @staticmethod
    def release(d) -> Release:
        raise NotImplementedError

    def commit_of(self, release):
        raise NotImplementedError

    def archive_path(self, sha, fmt):
        raise NotImplementedError

    def download_asset(self, asset, dest):
        raise NotImplementedError

    def __init__(self, host, project, label):
        self.host, self.project, self.label = host, project, label
        self.answers = {}         # see json(): each asked once per run
        self.listed = None        # see releases(): all of them, once per run
        self.cli = cli_command(self.CLI_VAR, self.CLI)

    where = property(lambda self: self.label)    # for messages

    def api_url(self):
        """Base URL of the REST API on the host (without the CLI)."""
        raise NotImplementedError

    def token_vars(self):
        """The variables a token is taken from for this host, as the CLI
        does - only for its default host, or the one its host variable
        names: a token must not go to any host a registry names."""
        raise NotImplementedError

    def token_hint(self):
        """What to set for a token for this host, for messages."""
        raise NotImplementedError

    def token(self):
        """(variable, token) for asking without the CLI; (None, None)
        without one: anonymous."""
        return next(((v, os.environ[v]) for v in self.token_vars() if os.environ.get(v)),
                    (None, None))

    def auth_header(self, token):
        raise NotImplementedError

    def shown(self, path):
        """The request, for messages."""
        return f"'{self.CLI} api {path}'" if self.cli else f"GET {self.url(path)}"

    def url(self, path):
        base = self.api_url()
        test = os.environ.get(TEST_API)
        return f"{test.rstrip('/')}/{base.split('://', 1)[1]}{path}" if test else base + path

    def api(self, path, headers=(), stdout=None):
        """Raw response of a GET request; NotFound for HTTP 404. The host is
        always given: the CLIs would otherwise take it from the environment
        (GH_HOST) or from the repository they run in."""
        if not self.cli:
            return self.http_api(path, headers, stdout)
        args = ["api", "--hostname", self.host]
        for h in headers:
            args += ["-H", h]
        try:
            p = subprocess.run(self.cli + args + [path], stdout=stdout or subprocess.PIPE,
                               stderr=subprocess.PIPE, env=clean_env())
        except OSError as e:
            raise FsError(f"cannot run the {self.CLI_NAME} '{self.cli[0]}' ({e.strerror})"
                          + (f" - fix or unset {self.CLI_VAR}" if os.environ.get(self.CLI_VAR)
                             else ""))
        if p.returncode:
            err = p.stderr.decode("utf-8", "replace").strip()
            if re.search(r"\bHTTP 404\b", err):
                raise NotFound(err)
            last = err.splitlines()[-1] if err else f"exit code {p.returncode}"
            raise FsError(f"{self.label}: {self.shown(path)} failed: {last}")
        return p.stdout

    def http_api(self, path, headers, stdout):
        """api() without the CLI: urllib, with a token if there is one."""
        from urllib.error import HTTPError                # here: slow to import
        pairs = [tuple(x.strip() for x in h.split(":", 1)) for h in headers]
        var, token = self.token()
        if token:
            pairs.append(self.auth_header(token))
        try:
            return http_get(self.url(path), f"{self.label}: {self.shown(path)}", pairs, stdout)
        except HTTPError as e:
            if e.code == 404:
                raise NotFound(f"HTTP 404 ({self.shown(path)})")
            hint = ""
            if e.code in (401, 403, 429):
                limited = e.code == 429 or (e.headers or {}).get("X-RateLimit-Remaining") == "0"
                what = "rate limit" if limited else "no access"
                if not var:
                    hint = f" ({what} - install the {self.CLI_NAME} ({self.CLI_URL}) and log " \
                           f"in, or set {self.token_hint()})"
                else:
                    hint = f" (is {var} valid?)" if e.code == 401 else f" ({what})"
            raise FsError(f"{self.label}: {self.shown(path)} failed: HTTP {e.code} {e.reason}"
                          + hint)

    def json(self, path):
        """The answer to a GET request - asked once per run: release lists
        and releases are needed several times (release selection, releases
        skipped, the latest), also by entries with other selections."""
        if path not in self.answers:
            try:
                self.answers[path] = json.loads(self.api(path).decode("utf-8"))
            except NotFound as e:
                self.answers[path] = e
            except ValueError as e:
                raise FsError(f"{self.label}: unexpected answer to {self.shown(path)}: {e}")
        if isinstance(self.answers[path], NotFound):
            raise self.answers[path]
        return self.answers[path]

    def not_found(self):
        hint = "" if self.cli or self.token()[1] else \
            f" - without the {self.CLI_NAME}, set {self.token_hint()}"
        return FsError(f"{self.KIND} {self.label} not found (or no access{hint})")

    def check_project(self):
        """Error if the project doesn't exist (or isn't accessible)."""
        try:
            self.json(self.project_path)
        except NotFound:
            raise self.not_found()

    def get(self, path):
        """Release at an API path, None if there is none."""
        try:
            d = self.json(path)
        except NotFound:
            return None
        return None if d.get("draft") else self.release(d)      # drafts: as if not there

    def latest(self):
        """The release the platform calls latest, None if there is none."""
        r = self.get(self.latest_path)
        if not r:
            self.check_project()
        return r

    def by_tag(self, tag):
        return self.get(self.tag_path(quote(tag, safe="")))

    def releases(self, limit=None):
        """All releases (page by page, independent of the CLI's paging); with
        limit, at least that many (if there are) - the platforms list the
        newest first, by their own order."""
        if self.listed is not None:
            return self.listed
        result, page = [], 1
        while True:
            try:
                items = self.json(f"{self.list_path}?per_page={self.PER_PAGE}&page={page}")
            except NotFound:
                raise self.not_found()
            if not isinstance(items, list):
                raise FsError(f"{self.label}: unexpected answer listing the releases")
            result += [self.release(d) for d in items if not d.get("draft")]   # drafts: none
            if len(items) < self.PER_PAGE:
                self.listed = result
                return result
            if limit and len(result) >= limit:
                return result
            page += 1

    def source_archive(self, release, fmt):
        """The source code archive of a release as an asset named
        <repo>-<tag>.<fmt>; its id is the commit of the tag, which changes
        when the tag is moved (the platform makes the archive on request:
        no digest)."""
        if fmt not in self.SOURCE_FORMATS:
            raise FsError(f"{self.label}: no source code archive '{fmt}' (formats: "
                          f"{', '.join(self.SOURCE_FORMATS)})")
        sha = self.commit_of(release)
        return SourceArchive(archive_name(self.project, release, fmt), sha,
                             path=self.archive_path(sha, fmt))

    def listed_archive(self, release, fmt):
        """The source code archive as releases --assets lists it: by name
        only, without asking for the commit."""
        if fmt not in self.SOURCE_FORMATS:
            raise FsError(f"{self.label}: no source code archive '{fmt}' (formats: "
                          f"{', '.join(self.SOURCE_FORMATS)})")
        return SourceArchive(archive_name(self.project, release, fmt), "")

    def download(self, asset, dest):
        if isinstance(asset, SourceArchive):
            with open(dest, "wb") as f:
                self.api(asset.path, stdout=f)
        else:
            self.download_asset(asset, dest)


def archive_name(project, release, fmt):
    """Name of a release's source code archive: <repo>-<tag>.<fmt>."""
    return f"{project.rsplit('/', 1)[-1]}-{release.tag.replace('/', '-')}.{fmt}"


class GitHub(Platform):
    """Releases of a GitHub repository (also GitHub Enterprise)."""

    CLI, CLI_VAR, CLI_NAME, CLI_URL, KIND = \
        "gh", "ASSETSYNC_GH", "GitHub CLI", "https://cli.github.com", "repository"
    SOURCE_FORMATS = ("zip", "tar.gz")

    def cloud(self):
        return self.host == "github.com" or self.host.endswith(".ghe.com")

    def api_url(self):
        return f"https://api.{self.host}/" if self.cloud() else f"https://{self.host}/api/v3/"

    def token_vars(self):
        if self.cloud():
            return ("GH_TOKEN", "GITHUB_TOKEN")
        return ("GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN") \
            if self.host == env_host("GH_HOST") else ()

    def token_hint(self):
        return "GH_TOKEN" if self.cloud() else f"GH_ENTERPRISE_TOKEN and GH_HOST={self.host}"

    def auth_header(self, token):
        return "Authorization", f"Bearer {token}"

    project_path = property(lambda self: f"repos/{self.project}")
    list_path = property(lambda self: f"repos/{self.project}/releases")
    # marked as latest, or the newest that is neither a prerelease nor a draft
    latest_path = property(lambda self: f"repos/{self.project}/releases/latest")

    def tag_path(self, tag):
        return f"repos/{self.project}/releases/tags/{tag}"

    @staticmethod
    def release(d):
        assets = [Asset(a.get("name", ""), str(a.get("id", "")), a.get("size"),
                        a.get("digest")) for a in d.get("assets") or []]
        return Release(d.get("tag_name", ""), d.get("name") or "",
                       d.get("published_at") or d.get("created_at") or "",
                       d.get("html_url", ""), bool(d.get("prerelease")),
                       assets, d.get("body") or "")

    def commit_of(self, release):
        """The commit of a release's tag: one more request (the release
        doesn't say) - only its id, not the whole commit; once per run."""
        path = f"repos/{self.project}/commits/refs/tags/{quote(release.tag, safe='')}"
        if path not in self.answers:
            try:
                self.answers[path] = self.api(path, headers=["Accept: application/vnd.github.sha"]
                                              ).decode("utf-8", "replace").strip()
            except NotFound:
                self.answers[path] = ""
        sha = self.answers[path]
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
            raise FsError(f"{self.label}: commit of tag {release.tag} not found")
        return sha

    def archive_path(self, sha, fmt):
        return f"repos/{self.project}/{'zipball' if fmt == 'zip' else 'tarball'}/{sha}"

    def download_asset(self, asset, dest):
        with open(dest, "wb") as f:
            self.api(f"repos/{self.project}/releases/assets/{asset.id}",
                     headers=["Accept: application/octet-stream"], stdout=f)


class GitLab(Platform):
    """Releases of a GitLab project (gitlab.com or self-managed). Assets are
    the release's links; GitLab reports no digests. Releases with a future
    release date ('upcoming') count as prereleases; there are no drafts."""

    CLI, CLI_VAR, CLI_NAME, CLI_URL, KIND = \
        "glab", "ASSETSYNC_GLAB", "GitLab CLI", "https://gitlab.com/gitlab-org/cli", "project"
    SOURCE_FORMATS = ("zip", "tar.gz", "tar.bz2", "tar")

    def api_url(self):
        return f"https://{self.host}/api/v4/"

    def token_vars(self):
        return ("GITLAB_TOKEN", "GITLAB_ACCESS_TOKEN") \
            if self.host in ("gitlab.com", env_host("GITLAB_HOST"), env_host("GL_HOST")) else ()

    def token_hint(self):
        return "GITLAB_TOKEN" + ("" if self.host == "gitlab.com" else
                                 f" and GITLAB_HOST={self.host}")

    def auth_header(self, token):
        return "Private-Token", token

    pid = property(lambda self: quote(self.project, safe=""))
    project_path = property(lambda self: f"projects/{self.pid}")
    list_path = property(lambda self: f"projects/{self.pid}/releases")
    # the newest by release date
    latest_path = property(lambda self: f"projects/{self.pid}/releases/permalink/latest")

    def tag_path(self, tag):
        return f"projects/{self.pid}/releases/{tag}"

    @staticmethod
    def release(d):
        links = (d.get("assets") or {}).get("links") or []
        assets = [Asset(a.get("name", ""), str(a.get("id", "")), url=a.get("url", ""))
                  for a in links]
        return Release(d.get("tag_name", ""), d.get("name") or "",
                       d.get("released_at") or d.get("created_at") or "",
                       (d.get("_links") or {}).get("self", ""),
                       bool(d.get("upcoming_release")), assets,
                       d.get("description") or "", commit=(d.get("commit") or {}).get("id") or "")

    def commit_of(self, release):
        if not release.commit:     # GitLab leaves it out without access to the repository
            raise FsError(f"{self.label}: commit of tag {release.tag} not found (no access to "
                          "its repository?)")
        return release.commit

    def archive_path(self, sha, fmt):
        return f"projects/{self.pid}/repository/archive.{fmt}?sha={sha}"

    def api_path(self, url):
        """API path for downloading a link on this host - with the login, as
        private projects need: API URLs (e.g. generic packages), and job
        artifact and upload URLs, which have API equivalents. None
        for other URLs."""
        u = urlparse(url)
        if (u.hostname or "").lower() != self.host or u.scheme not in ("https", "http"):
            return None
        path = u.path         # still percent-encoded, as the API wants it
        query = f"?{u.query}" if u.query else ""
        if "/api/v4/" in path:
            return path.split("/api/v4/", 1)[1] + query
        m = re.fullmatch(r"/(.+?)/-/jobs/(\d+)/artifacts/raw/(.+)", path)
        if m:
            return f"projects/{quote(unquote(m.group(1)), safe='')}/jobs/{m.group(2)}" \
                   f"/artifacts/{m.group(3)}{query}"
        m = re.fullmatch(r"/-/project/(\d+)/uploads/([0-9a-f]{32})/(.+)", path)
        if m:
            return f"projects/{m.group(1)}/uploads/{m.group(2)}/{m.group(3)}"
        m = re.fullmatch(r"/(.+?)/uploads/([0-9a-f]{32})/(.+)", path)
        if m:
            return f"projects/{quote(unquote(m.group(1)), safe='')}/uploads/{m.group(2)}" \
                   f"/{m.group(3)}"
        return None

    def download_asset(self, asset, dest):
        path = self.api_path(asset.url)
        if path:
            with open(dest, "wb") as f:
                self.api(path, stdout=f)
        else:
            http_download(asset.url, dest, f"{asset.name} of {self.label}")


def http_download(url, dest, what):
    """Plain download of a URL elsewhere (no login: public files only)."""
    from urllib.error import HTTPError                # here: slow to import
    scheme = urlparse(url).scheme
    if scheme not in ("https", "http"):
        raise FsError(f"{what}: cannot download '{url}'")
    if scheme == "http":
        warn(f"{what}: downloading over unencrypted http ({url})")
    try:
        with open(dest, "wb") as f:
            http_get(url, f"{what}: download of {url}", dest=f)
    except HTTPError as e:
        raise FsError(f"{what}: download of {url} failed: HTTP {e.code} (only links to API "
                      "URLs, job artifacts and uploads of the project are downloaded with "
                      "your login)")
    except OSError as e:
        raise FsError(f"{what}: download of {url} failed: {e}")


class LocalAsset(Asset):
    """An asset in a local folder: its digest is computed when needed - or
    taken from local_digest(), as long as the file is unchanged."""

    # a property where Asset has a field: fine at runtime, not for type checkers
    @property
    def digest(self):  # pyright: ignore[reportIncompatibleVariableOverride]
        if self._digest is None:
            self._digest = local_digest(self.url)
        return self._digest

    @digest.setter
    def digest(self, value):  # pyright: ignore[reportIncompatibleVariableOverride]
        self._digest = value


# a file changed this recently may still change within the same modification
# time: its digest isn't remembered (like git's "racily clean" entries)
LOCAL_DIGEST_SETTLED = 3


def local_digest(path, fresh=False):
    """sha256 of a file in a local folder (see map) - remembered in the
    download cache with its size and modification time, so that status
    doesn't read big assets again on every call (a network share!); read
    again when they change, and always with fresh (pull, verify: what is
    installed is what was read). Never fails for the cache."""
    st = os.stat(path)
    stamp = f"{st.st_size} {st.st_mtime_ns} {st.st_ino}"
    memo = cache_root() / "local" / hashlib.sha256(str(path).encode("utf-8")).hexdigest()
    if not fresh:
        try:
            lines = memo.read_text(encoding="utf-8").split("\n")
            if lines[0] == stamp and lines[1].startswith("sha256:"):
                return lines[1]
        except (OSError, IndexError):
            pass
    digest = sha256_file(path)[0]
    if time.time() - st.st_mtime > LOCAL_DIGEST_SETTLED:
        try:
            memo.parent.mkdir(parents=True, exist_ok=True)
            part = memo.with_name(f"{memo.name}.tmp{os.getpid()}")
            part.write_text(f"{stamp}\n{digest}\n{path}\n", encoding="utf-8")
            os.replace(part, memo)
        except OSError:
            pass
    return digest


def flat_tag(name):
    """Tag of a file in a flat local folder: its name without the extension
    ('.tar.gz' and the like count as one): rel1.7z, rel1.tar.gz -> rel1."""
    stem, dot, _ = name.rpartition(".")
    if not dot or not stem:
        return name
    if stem.lower().endswith(".tar") and len(stem) > 4:
        stem = stem[:-4]
    return stem


class LocalFolder:
    """Releases in a local folder a source URL is mapped to (see map), for
    local development and tests: each subdirectory is a release named like
    its tag, its files are the assets - or, flat, its files are the assets,
    grouped into releases by their names without extension. With a pattern,
    only the matching subdirectories (flat: files) count, so several sources
    can share a folder. A release is dated by its newest file, which makes
    it newer than others - or by_name (--sort name): its name. No notes or
    prereleases; nothing is downloaded (only their digests are remembered, see
    local_digest())."""

    def __init__(self, folder, url, flat=False, pattern=None, by_name=False):
        self.dir, self.flat, self.pattern, self.by_name = Path(folder), flat, pattern, by_name
        self.host, self.project = parse_url(url)
        self.label = self.project
        self.listed = None        # see releases(): listed once per run

    where = property(lambda self: f"{self.label} (local folder {self.place})")
    place = property(lambda self: f"{self.dir}" + (f", only {self.pattern}" if self.pattern else ""))

    def matches(self, name):
        return not self.pattern or fnmatch.fnmatchcase(name, self.pattern)

    def check_project(self):
        if not self.dir.is_dir():
            raise FsError(f"local folder {self.dir} of {self.label} not found (see "
                          "'git assetsync source map')")

    @staticmethod
    def files_in(d):
        return sorted((f for f in d.iterdir() if f.is_file() and not f.name.startswith(".")),
                      key=lambda f: f.name)

    def release(self, tag, files, d):
        """The release tag with these files as assets (none: dated by d)."""
        stats = [(f, f.stat()) for f in files]
        mtime = max([st.st_mtime for _, st in stats] or [d.stat().st_mtime])
        date = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(mtime)) + \
            f".{int(mtime % 1 * 1e6):06d}Z"
        assets = [LocalAsset(f.name, f.name, st.st_size, url=str(f)) for f, st in stats]
        return Release(tag, tag, date, "", assets=assets, local=True,
                       sort_key=tag if self.by_name else "")

    def releases(self, limit=None):
        if self.listed is None:
            self.listed = self.list_releases()
        return self.listed

    def list_releases(self):
        self.check_project()
        if self.flat:
            groups = {}
            for f in self.files_in(self.dir):
                if self.matches(f.name):
                    groups.setdefault(flat_tag(f.name), []).append(f)
            return [self.release(tag, files, self.dir) for tag, files in sorted(groups.items())]
        return [self.release(d.name, self.files_in(d), d) for d in sorted(self.dir.iterdir())
                if d.is_dir() and not d.name.startswith(".") and self.matches(d.name)]

    def latest(self):
        rels = self.releases()
        return max(rels, key=lambda r: r.order) if rels else None

    def listed_archive(self, release, fmt):
        return self.source_archive(release, fmt)

    def source_archive(self, release, fmt):
        """The release's file named like its source code archive."""
        name = archive_name(self.project, release, fmt)
        found = next((a for a in release.assets if a.name == name), None)
        if not found:
            raise FsError(f"release {release.tag} of {self.where} has no {name} (its source "
                          "code archive)")
        return found

    def by_tag(self, tag):
        self.check_project()
        if not tag or tag in (".", "..") or re.search(r"[/\\]", tag):
            return None
        if self.flat:
            files = [f for f in self.files_in(self.dir)
                     if flat_tag(f.name) == tag and self.matches(f.name)]
            return self.release(tag, files, self.dir) if files else None
        d = self.dir / tag
        return self.release(tag, self.files_in(d), d) if d.is_dir() and self.matches(tag) else None


PLATFORMS = {"github": GitHub, "gitlab": GitLab}
# source URLs mapped to local folders (see map): normalized URL -> Mapping;
# loaded by main()
MAPPINGS = {}
MAP_VARS = ("localpath", "layout", "pattern", "sort")
MAP_REGEX = r"^assetsync\..+\.(" + "|".join(MAP_VARS) + ")$"
Mapping = namedtuple("Mapping", "scope key url folder flat pattern by_name")


def local_mappings(scope=None):
    """List of Mappings from assetsync.<url>.localpath entries (with layout =
    flat, pattern and sort = name in the same scope), in git's precedence
    order (system, global, local: last wins)."""
    paths, more = [], {}
    for sc, key, val in config_list():
        if scope and sc != scope.lstrip("-") or not re.match(MAP_REGEX, key):
            continue
        val = val or ""
        url, _, var = key[len("assetsync."):].rpartition(".")
        if var == "localpath":
            paths.append((sc, key, url, val))
        else:
            more[(sc, url, var)] = val
    return [Mapping(sc, key, url, d, more.get((sc, url, "layout"), "").strip().lower() == "flat",
                    more.get((sc, url, "pattern")) or None,
                    more.get((sc, url, "sort"), "").strip().lower() == "name")
            for sc, key, url, d in paths]


def mapping_text(m):
    """'FOLDER (flat, only PATTERN, sorted by name)' of a mapping."""
    opts = (["flat"] if m.flat else []) + ([f"only {m.pattern}"] if m.pattern else []) \
        + (["sorted by name"] if m.by_name else [])
    return f"{m.folder}" + (f" ({', '.join(opts)})" if opts else "")


def mappings_for(url, scope=None):
    """local_mappings() for this URL only."""
    return [m for m in local_mappings(scope) if norm_url(m.url) == norm_url(url)]


def parse_url(url):
    """(host, project path) of a source URL."""
    u = urlparse(url)
    path = norm_url(u.path.split("/-/")[0]).strip("/")
    if u.scheme not in ("https", "http") or not u.hostname or not path:
        raise FsError(f"'{url}' is not a URL like https://github.com/owner/repo")
    return u.hostname.lower(), path


def source_url(arg):
    """URL for add's SOURCE argument: 'owner/repo' means github.com."""
    if re.fullmatch(r"[\w.-]+/[\w.-]+", arg):
        return f"https://github.com/{norm_url(arg)}"
    host, path = parse_url(arg)
    return f"{urlparse(arg).scheme}://{host}/{path}"


_origins = {}


def platform_of(url, kind=None, remote=False):
    """Platform client for a source URL - its local folder if it is mapped
    to one (unless remote); kind: its type key, else derived from the host.
    One per source and run, so that it asks each thing once (see json())."""
    key = (norm_url(url), (kind or "").lower(), remote)
    if key not in _origins:
        _origins[key] = new_origin(url, kind, remote)
    return _origins[key]


def new_origin(url, kind, remote):
    if not remote and norm_url(url) in MAPPINGS:
        m = MAPPINGS[norm_url(url)]
        return LocalFolder(m.folder, url, m.flat, m.pattern, m.by_name)
    host, path = parse_url(url)
    kind = (kind or ("github" if host == "github.com" else
                     "gitlab" if host == "gitlab.com" or "gitlab" in host.split(".")[0]
                     else "")).lower()
    if kind not in PLATFORMS:
        if kind:
            raise FsError(f"{url}: unknown type '{kind}' (supported: "
                          f"{', '.join(sorted(PLATFORMS))})")
        raise FsError(f"{url}: platform of {host} unknown - give its type (add --type "
                      "github|gitlab, or 'git assetsync source set <source> --type "
                      "github|gitlab')")
    if kind == "github" and path.count("/") != 1:
        raise FsError(f"'{url}' is not a GitHub repository URL (https://{host}/owner/repo)")
    if path.count("/") < 1:
        raise FsError(f"'{url}' is not a GitLab project URL (https://{host}/group/project)")
    return PLATFORMS[kind](host, path, path)


def is_pattern(rule):
    return any(c in rule for c in "*?[")


def may_take(release, rule, prerelease):
    """Whether a selection (rule, prerelease) lets an entry take release:
    a prerelease only with prerelease, a pattern must match (an exact tag
    is checked by the caller)."""
    return (prerelease or not release.prerelease) and \
        (not rule or not is_pattern(rule) or fnmatch.fnmatchcase(release.tag, rule))


def select_release(origin, rule, prerelease):
    """The release a source takes: an exact tag (pinned), the newest release
    by date whose tag matches a pattern, or - without rule - the latest.
    Tags are opaque: never compared or sorted by name. Prereleases only
    with prerelease (or when pinned to one); drafts aren't listed at all."""
    if rule and not is_pattern(rule):
        r = origin.by_tag(rule)
        if not r:
            raise FsError(f"no release with tag '{rule}' in {origin.where}")
        return r
    if not rule and not prerelease:
        r = origin.latest()
        if not r:
            raise FsError(f"no release in {origin.where}")
        return r
    cands = [r for r in origin.releases() if may_take(r, rule, prerelease)]
    if not cands:
        what = f"with a tag matching '{rule}'" if rule else ""
        raise FsError(f"no release {what} in {origin.where}".replace("  ", " ")
                      + ("" if prerelease else " (prereleases not counted)"))
    return max(cands, key=lambda r: r.order)


def matching_assets(release, patterns, excludes=()):
    """The assets of release matching one of patterns (a list; none: none) -
    but none matching one of excludes (as git-filesync's include / exclude)."""
    def matches(name, globs):
        return any(fnmatch.fnmatchcase(name, p) for p in globs)
    return [a for a in release.assets if matches(a.name, patterns)
            and not matches(a.name, excludes)]


def select_assets(release, patterns, label, excludes=()):
    """The assets an entry takes (see matching_assets()); an error if that is
    none."""
    found = matching_assets(release, patterns, excludes)
    if found:
        return found
    if not release.assets:
        raise FsError(f"release {release.tag} of {label} has no assets")
    what = " and ".join(([f"matching {', '.join(repr(p) for p in patterns)}"] if patterns else [])
                        + ([f"not matching {', '.join(repr(p) for p in excludes)}"]
                           if excludes else []))
    raise FsError(f"release {release.tag} of {label} has no asset {what} "
                  f"(assets: {', '.join(a.name for a in release.assets)})")


def check_sourcecode(url, kind, fmt):
    """Error if the platform of a source offers no source code archive in
    format fmt - also for a source mapped to a local folder (offline)."""
    platform = type(platform_of(url, kind, remote=True))
    if fmt and fmt not in platform.SOURCE_FORMATS:
        raise FsError(f"{url}: no source code archive '{fmt}' (formats: "
                      f"{', '.join(platform.SOURCE_FORMATS)})")


def entry_assets(origin, release, patterns, sourcecode, excludes=(), listing=False):
    """The assets an entry takes (see select_assets()); with sourcecode,
    the release's source code archive in that format too - then no
    uploaded asset matching is no error: it takes the archive. With
    listing (for releases --assets): none is no error, the archive only
    named."""
    def uploaded():
        return matching_assets(release, patterns, excludes) if listing else \
            select_assets(release, patterns, origin.label, excludes)
    if not sourcecode:
        return uploaded()
    archive = (origin.listed_archive if listing else origin.source_archive)(release, sourcecode)
    # a local folder's archive is one of its files: not twice
    assets = [a for a in matching_assets(release, patterns, excludes) if a is not archive]
    if any(a.name == archive.name for a in assets):
        raise FsError(f"the source code archive and an asset of release {release.tag} of "
                      f"{origin.label} are both named {archive.name} - take them with two entries")
    return assets + [archive]


def assets_digest(pairs):
    """The digest recorded for an entry's assets [(name, digest)]: that of
    the asset if it is one, else one over all names and digests. None if a
    digest is missing."""
    if not pairs or any(not d or not d.lower().startswith("sha256:") for _, d in pairs):
        return None
    if len(pairs) == 1:
        return pairs[0][1].lower()
    text = "".join(f"{n}\t{d.lower()}\n" for n, d in sorted(pairs))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def assets_id(assets):
    """For assets the platform reports no digest of (GitLab, older GitHub
    releases): a fingerprint of what it reports about them instead - name,
    id, URL, size - which changes when one is replaced (a new upload, a link
    to another URL). None if there are digests: they say more."""
    if assets_digest([(a.name, a.digest) for a in assets]):
        return None
    text = "".join(f"{a.name}\t{a.id}\t{a.url or ''}\t{'' if a.size is None else a.size}\n"
                   for a in sorted(assets, key=lambda a: a.name))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def cache_root():
    """The download cache: ASSETSYNC_CACHE, or the platform's cache dir."""
    if os.environ.get("ASSETSYNC_CACHE"):
        return Path(os.environ["ASSETSYNC_CACHE"])
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "git-assetsync"


def sha256_file(path):
    """('sha256:<hex>', size) of a file."""
    h, size = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            size += len(chunk)
    return "sha256:" + h.hexdigest(), size


def get_asset(origin, release, asset):
    """(file, digest) of an asset in the download cache, downloaded and
    checked first if it isn't there. Contents are kept by their SHA-256; an
    index maps platform, project, tag and asset to it, for platforms that
    report no digests (GitLab). Assets in a local folder are not copied:
    they are read where they are."""
    if isinstance(origin, LocalFolder):    # read now: the digest of what is taken
        asset.digest = local_digest(asset.url, fresh=True)
        return Path(asset.url), asset.digest
    root = cache_root()
    store, index = root / "sha256", root / "index"
    # with the URL where there is one (GitLab links): a link changed to point
    # elsewhere is another file, even with the same id
    key = "\n".join([type(origin).__name__, origin.host, origin.project, release.tag,
                     asset.id, asset.name] + ([asset.url] if asset.url else []))
    entry = index / hashlib.sha256(key.encode("utf-8")).hexdigest()
    listed = asset.digest.lower() if (asset.digest or "").lower().startswith("sha256:") else None
    known = listed            # else what the index says: no promise, a re-upload may differ
    if not known and entry.is_file():
        known = entry.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0].strip()
    if known and (store / known[7:]).is_file():
        try:
            os.utime(store / known[7:])       # last used: for cleaning up the cache
        except OSError:
            pass
        return store / known[7:], known
    try:
        store.mkdir(parents=True, exist_ok=True)
        index.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise FsError(f"cannot create the download cache {root} ({e.strerror}) - "
                      "set ASSETSYNC_CACHE to another directory")
    what = f"{asset.name} of {origin.label} {release.tag}"
    print(paint(f"Downloading {asset.name} ({origin.label} {release.tag}) ...", "dim", "err"),
          file=sys.stderr)
    tmp = store / f".tmp-{os.getpid()}-{entry.name[:16]}"
    try:
        origin.download(asset, tmp)
        digest, size = sha256_file(tmp)
        if listed and listed != digest:
            raise FsError(f"{what}: downloaded file has {digest}, but the release lists {listed}")
        if asset.size is not None and asset.size != size:
            raise FsError(f"{what}: downloaded {size} bytes, but the release lists {asset.size}")
        os.replace(tmp, store / digest[7:])
    finally:
        if tmp.exists():
            tmp.unlink()
    part = entry.with_name(f"{entry.name}.tmp{os.getpid()}")
    # the digest; then what it is, for 'cache list'
    part.write_text(f"{digest}\n{origin.host}/{origin.project}\t{release.tag}\t{asset.name}\n",
                    encoding="utf-8")
    os.replace(part, entry)
    auto_prune()
    return store / digest[7:], digest


def cache_files():
    """[(file, size, last used, [descriptions])] of the files in the cache,
    most recently used first. A description: 'host/project  tag  asset'."""
    root = cache_root()
    names = {}
    for f in (root / "index").glob("*") if (root / "index").is_dir() else []:
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        if lines and lines[0].startswith("sha256:") and len(lines) > 1:
            names.setdefault(lines[0][7:], []).append("  ".join(lines[1].split("\t")))
    result = []
    for f in (root / "sha256").glob("*") if (root / "sha256").is_dir() else []:
        if f.is_file() and not f.name.startswith("."):
            st = f.stat()
            result.append((f, st.st_size, st.st_mtime, sorted(names.get(f.name, []))))
    return sorted(result, key=lambda x: x[2], reverse=True)


def parse_size(text):
    """Bytes of '500M', '2G', '1.5GiB', '100k', '1000' (1024-based)."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([kmgt]?)(?:i?b)?\s*", text or "", re.I)
    if not m:
        raise FsError(f"'{text}' is not a size like 500M or 2G")
    return int(float(m.group(1)) * 1024 ** " kmgt".index(m.group(2).lower() or " "))


def cache_limits():
    """(max age in days, max size in bytes) from assetsync.cacheMaxAge
    (default CACHE_MAX_AGE) and assetsync.cacheMaxSize (default none);
    None = no limit ('0' or 'off')."""
    age, size = config_get("assetsync.cacheMaxAge"), config_get("assetsync.cacheMaxSize")
    return (age_limit(age, "assetsync.cacheMaxAge") if age else CACHE_MAX_AGE,
            size_limit(size) if size else None)


LIMIT_OFF = ("0", "off", "false", "no", "never")


def age_limit(text, what):
    """Days of a cache age limit (config or option): None for none (0, off)."""
    if text.strip().lower() in LIMIT_OFF:
        return None
    if not text.strip().isdigit():
        raise FsError(f"{what}: '{text}' is not a number of days")
    return int(text)


def size_limit(text):
    """Bytes of a cache size limit (config or option): None for none (0, off)."""
    return None if text.strip().lower() in LIMIT_OFF else parse_size(text)


def prune_cache(max_age, max_size, dry_run=False, grace=True, everything=False):
    """Remove from the cache what wasn't used for max_age days, then the
    least recently used until it is at most max_size - with grace never what
    was used in the last minutes; also leftovers (unfinished downloads, index entries
    without their file). everything: all of it (clear). Returns the removed
    [(file, size, last used, descriptions)]."""
    now, removed = time.time(), []
    files = cache_files()
    total = sum(size for _, size, _, _ in files)
    for item in reversed(files):                  # least recently used first
        f, size, used, _ = item
        if grace and now - used < CACHE_GRACE:
            continue
        if everything or (max_age is not None and now - used > max_age * 86400) or \
                (max_size is not None and total > max_size):
            if not dry_run:
                try:
                    f.unlink()
                except OSError:
                    continue
            removed.append(item)
            total -= size
    if not dry_run:
        root = cache_root()
        gone = {f.name for f, _, _, _ in removed}
        for f in (root / "index").glob("*") if (root / "index").is_dir() else []:
            try:
                if ".tmp" in f.name:
                    stale = now - f.stat().st_mtime > 86400
                else:
                    first = f.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
                    stale = first[7:] in gone or not (root / "sha256" / first[7:]).is_file()
                if stale:
                    f.unlink()
            except OSError:
                pass
        for f in (root / "sha256").glob(".tmp-*") if (root / "sha256").is_dir() else []:
            try:
                if now - f.stat().st_mtime > 86400:
                    f.unlink()
            except OSError:
                pass
        # digests of files in local folders (local_digest()): all with clear,
        # else those of files no longer there
        for f in (root / "local").glob("*") if (root / "local").is_dir() else []:
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
                if everything or len(lines) < 3 or not Path(lines[2]).is_file() or \
                        ".tmp" in f.name and now - f.stat().st_mtime > 86400:
                    f.unlink()
            except OSError:
                pass
    return removed


# auto_prune() after downloads: not with -n (set by run())
AUTO_PRUNE = {"on": True}


def auto_prune():
    """After a download: clean up the cache by the configured limits, at most
    once a day. Never fails a command."""
    if not AUTO_PRUNE["on"]:
        return
    marker = cache_root() / "last-prune"
    try:
        if marker.is_file() and time.time() - marker.stat().st_mtime < CACHE_PRUNE_EVERY:
            return
        max_age, max_size = cache_limits()
        marker.write_text("", encoding="ascii")
        if max_age is not None or max_size is not None:
            prune_cache(max_age, max_size)
    except (FsError, OSError) as e:
        warn(f"download cache not cleaned up: {e}")


# --------------------------------------------------------------------------
# filters: unpacking archives and selecting files, without running code
# --------------------------------------------------------------------------

# filter steps; the options of filter add / set have the same names
STEPS = ("extract", "subdir", "strip", "include", "exclude", "move", "copy", "apply",
         "executable", "eol", "changelog", "convert", "run")
EOL_MODES = ("lf", "crlf", "native")
# the steps that run commands: only in trusted filters (see trust)
COMMAND_STEPS = ("convert", "run")
# placeholders in the target of move / copy, for a file a/b/c.txt
PLACEHOLDERS = ("path", "dir", "parent", "name", "stem", "ext")
WIN_RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?")


def safe_path(name, what):
    """Normalized relative path of an archive member (or asset), None for
    the archive's root; an error for paths that could escape the target or
    that are no valid file names on every platform (Windows included)."""
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    if name.startswith(("/", "\\")) or ".." in parts:
        raise FsError(f"{what}: unsafe path '{name}'")
    for p in parts:
        if p.lower().rstrip(". ") == ".git":
            raise FsError(f"{what}: unsafe path '{name}' (.git)")
        if re.search(r'[<>:"|?*\x00-\x1f]', p) or p[-1] in ". " or WIN_RESERVED.fullmatch(p):
            raise FsError(f"{what}: '{name}' is not a valid file name on every platform")
    return "/".join(parts) or None


class Work:
    """Temporary files of a filter run. The files of a stage are
    {path: (file, executable)}; files are never changed once written."""

    def __init__(self, what, cwd=None, env=None, trusted=()):
        self.what = what
        self.dir = Path(tempfile.mkdtemp(prefix="assetsync-"))
        self.n = self.size = self.count = 0
        self.cwd, self.env = cwd, env or {}   # for commands: repository root, ASSETSYNC_*
        self.trusted = set(trusted)           # filters whose commands may run
        self.changelog = []                   # [(path, text)] the changelog steps read

    def replace(self, data):
        """A new file with this content, replacing one of the stage: not
        counted again for the limits."""
        self.n += 1
        dest = self.dir / str(self.n)
        dest.write_bytes(data)
        return dest

    def new_dir(self):
        self.n += 1
        d = self.dir / f"d{self.n}"
        d.mkdir()
        return d

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        shutil.rmtree(self.dir, ignore_errors=True)

    def copy(self, src, size_hint=None):
        """A new file with the content of the stream src, within the limits."""
        self.count += 1
        if self.count > MAX_EXTRACT_FILES:
            raise FsError(f"{self.what}: more than {MAX_EXTRACT_FILES} files")
        self.n += 1
        dest = self.dir / str(self.n)
        with open(dest, "wb") as f:
            for chunk in iter(lambda: src.read(1 << 20), b""):
                self.size += len(chunk)
                if self.size > MAX_EXTRACT_SIZE:
                    raise FsError(f"{self.what}: more than {MAX_EXTRACT_SIZE >> 30} GiB unpacked")
                f.write(chunk)
        return dest


def add_member(files, rel, value, what):
    if rel in files:
        raise FsError(f"{what}: '{rel}' comes more than once")
    files[rel] = value


def archive_kind(path):
    """'zip', 'tar', '7z', 'gz', 'bz2', 'xz' by the content, or None."""
    with open(path, "rb") as f:
        head = f.read(265)
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return "zip"
    if head.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "7z"
    if head[257:262] == b"ustar":
        return "tar"
    for magic, kind in ((b"\x1f\x8b", "gz"), (b"BZh", "bz2"), (b"\xfd7zXZ\x00", "xz")):
        if head.startswith(magic):
            return "tar" if tarfile.is_tarfile(str(path)) else kind
    return None


def extract_zip(path, name, files, work):
    what = f"{work.what}: {name}"
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                mode = info.external_attr >> 16 if info.create_system == 3 else 0
                if info.filename.endswith("/") or stat.S_ISDIR(mode):
                    continue
                if stat.S_ISLNK(mode):
                    raise FsError(f"{what}: '{info.filename}' is a symbolic link")
                if mode and not stat.S_ISREG(mode):
                    raise FsError(f"{what}: '{info.filename}' is no regular file")
                if info.flag_bits & 1:
                    raise FsError(f"{what}: '{info.filename}' is encrypted")
                rel = safe_path(info.filename, what)
                if rel:
                    with z.open(info) as src:
                        add_member(files, rel, (work.copy(src), bool(mode & 0o100)), what)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, OSError) as e:
        raise FsError(f"{what}: cannot unpack: {e}")


def extract_tar(path, name, files, work):
    what = f"{work.what}: {name}"
    try:
        with tarfile.open(str(path), "r:*") as t:
            for m in t:
                if m.isdir():
                    continue
                if m.issym() or m.islnk():
                    raise FsError(f"{what}: '{m.name}' is a {'symbolic' if m.issym() else 'hard'}"
                                  " link")
                if not m.isfile():
                    raise FsError(f"{what}: '{m.name}' is no regular file")
                rel = safe_path(m.name, what)
                if rel:
                    add_member(files, rel, (work.copy(t.extractfile(m)), bool(m.mode & 0o100)),
                               what)
    except (tarfile.TarError, EOFError, OSError, zlib.error) as e:
        raise FsError(f"{what}: cannot unpack: {e}")


@functools.lru_cache(maxsize=None)
def sevenzip_command():
    """7-Zip: ASSETSYNC_7Z (split like a shell would), else 7zz, 7z, 7za or
    7zr on the PATH, on Windows also in Program Files; None if not found."""
    cmd = os.environ.get("ASSETSYNC_7Z", "").strip()
    if cmd:
        return shlex.split(cmd)
    for name in ("7zz", "7z", "7za", "7zr"):
        found = shutil.which(name)
        if found:
            return [found]
    if os.name == "nt":
        for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
            exe = Path(os.environ.get(var) or "/nonexistent") / "7-Zip" / "7z.exe"
            if exe.is_file():
                return [str(exe)]
    return None


def run_7z(what, command, args, optional):
    """Run a 7-Zip command; the optional switches are left out for older
    versions that don't know them (exit code 7: command line error)."""
    cmd = sevenzip_command()
    if not cmd:
        raise FsError(f"{what} is a 7z archive: unpacking it needs 7-Zip - install it "
                      "(https://www.7-zip.org; 7zz or 7z) or set ASSETSYNC_7Z")
    for opts in (optional, []):
        try:
            p = subprocess.run(cmd + [command] + opts + args, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=clean_env())
        except OSError as e:
            raise FsError(f"cannot run 7-Zip '{cmd[0]}' ({e.strerror}) - install it or set "
                          "ASSETSYNC_7Z")
        if p.returncode != 7 or not opts:
            break
    if p.returncode:        # 1 = warnings (e.g. files not extracted): not accepted
        msg = (p.stderr.strip() or p.stdout.strip()).decode("utf-8", "replace").splitlines()
        raise FsError(f"{what}: 7-Zip failed: {msg[-1] if msg else f'exit code {p.returncode}'}")
    return p.stdout


def extract_7z(path, name, files, work):
    """A 7z archive, with an external 7-Zip: its listing is checked first
    (links, special and encrypted files, unsafe paths, sizes), then it is
    unpacked into an empty directory, which is checked again (no links,
    valid names). The executable bit comes from the listing, so all
    platforms get the same."""
    what = f"{work.what}: {name}"
    listing = run_7z(what, "l", ["-slt", "--", str(path)], ["-sccUTF-8"])
    text = listing.decode("utf-8", "replace").replace("\r\n", "\n")
    if "\n----------\n" not in text:
        raise FsError(f"{what}: unexpected listing from 7-Zip")
    executable, size, count = {}, 0, 0
    for block in text.split("\n----------\n", 1)[1].split("\n\n"):
        info = {k: v for k, sep, v in (line.partition(" = ") for line in block.splitlines())
                if sep}
        member = info.get("Path")
        if member is None:
            continue
        win, _, unix = info.get("Attributes", "").partition(" ")
        if "D" in win or unix.startswith("d") or info.get("Folder") == "+":
            continue
        if info.get("Encrypted") == "+":
            raise FsError(f"{what}: '{member}' is encrypted")
        if unix[:1] == "l":
            raise FsError(f"{what}: '{member}' is a symbolic link")
        if unix[:1] not in ("", "-"):
            raise FsError(f"{what}: '{member}' is no regular file")
        parts = member.replace("\\", "/").split("/")
        if member.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", member) or ".." in parts:
            raise FsError(f"{what}: unsafe path '{member}'")
        size += int(info.get("Size") or 0)
        count += 1
        if work.size + size > MAX_EXTRACT_SIZE:
            raise FsError(f"{what}: more than {MAX_EXTRACT_SIZE >> 30} GiB unpacked")
        if work.count + count > MAX_EXTRACT_FILES:
            raise FsError(f"{what}: more than {MAX_EXTRACT_FILES} files")
        executable["/".join(p for p in parts if p not in ("", "."))] = unix[3:4] == "x"
    work.n += 1
    target = work.dir / f"7z-{work.n}"
    target.mkdir()
    run_7z(what, "x", ["-y", f"-o{target}", "--", str(path)],
           ["-sccUTF-8", "-bd", "-bso0", "-bsp0"])
    for root, dirs, names in os.walk(target):
        for n in dirs + names:
            p = Path(root) / n
            if p.is_symlink() or not (p.is_dir() or p.is_file()):
                raise FsError(f"{what}: '{p.relative_to(target).as_posix()}' is no regular file")
        for n in names:
            p = Path(root) / n
            rel = safe_path(p.relative_to(target).as_posix(), what)
            work.size += p.stat().st_size
            work.count += 1
            if work.size > MAX_EXTRACT_SIZE or work.count > MAX_EXTRACT_FILES:
                raise FsError(f"{what}: more than {MAX_EXTRACT_SIZE >> 30} GiB or "
                              f"{MAX_EXTRACT_FILES} files unpacked")
            add_member(files, rel, (p, executable.get(rel, False)), what)


def extract_single(path, name, kind, files, work):
    """A compressed single file (.gz, .bz2, .xz): named without the suffix."""
    what = f"{work.what}: {name}"
    opener = {"gz": gzip.open, "bz2": bz2.open, "xz": lzma.open}[kind]
    base = re.sub(r"(?i)\.(gz|bz2|xz)$", "", name)
    try:
        with opener(path) as src:
            add_member(files, base, (work.copy(src), False), what)
    except (OSError, EOFError, lzma.LZMAError, zlib.error) as e:
        raise FsError(f"{what}: cannot unpack: {e}")


def extract_all(files, work, what):
    """Unpack the archives files into one root; a file that is no archive
    is an error (as a broken one), and so is a path coming from two."""
    result = {}
    for rel, (path, executable) in sorted(files.items()):
        kind = archive_kind(path)
        if not kind:
            raise FsError(f"{what}: '{rel}' is not an archive (zip, tar, tar.gz/bz2/xz, "
                          ".gz/.bz2/.xz, 7z) - choose the archives with a pattern")
        if kind == "zip":
            extract_zip(path, rel, result, work)
        elif kind == "7z":
            extract_7z(path, rel, result, work)
        elif kind == "tar":
            extract_tar(path, rel, result, work)
        else:
            extract_single(path, rel, kind, result, work)
    return result


def glob_regex(pattern):
    """Regex for a gitignore-like pattern, matched against a path relative to
    the filter's root: without a '/' it matches a name at any depth, a
    leading or inner '/' anchors it, a trailing '/' matches directories only;
    '*' and '?' don't match '/', '**/' matches any number of directories. A
    matching directory stands for everything below it: the group 'item' is
    what matched - the file, or the outermost directory -, 'rest' the path
    below it (None for a file)."""
    dir_only = pattern.endswith("/")
    pat = pattern.strip("/")
    anchored = "/" in pattern.rstrip("/")
    rx, i = "", 0
    while i < len(pat):
        if pat.startswith("**/", i):
            rx, i = rx + "(?:[^/]*/)*", i + 3
        elif pat.startswith("**", i):
            rx, i = rx + ".*", i + 2
        elif pat[i] == "*":
            rx, i = rx + "[^/]*", i + 1
        elif pat[i] == "?":
            rx, i = rx + "[^/]", i + 1
        elif pat[i] == "[" and "]" in pat[i + 2:]:
            j = pat.index("]", i + 2)
            cls = pat[i + 1:j]
            rx += "[" + ("^" + cls[1:] if cls.startswith("!") else cls).replace("\\", "\\\\") + "]"
            i = j + 1
        else:
            rx, i = rx + re.escape(pat[i]), i + 1
    return re.compile(("" if anchored else "(?:.*?/)??") + f"(?P<item>{rx})"
                      + ("/(?P<rest>.*)" if dir_only else "(?:/(?P<rest>.*))?") + r"\Z", re.S)


def matched_item(rx, rel):
    """(what the pattern matched: rel or a directory above it, the path
    below that or None) - see glob_regex()."""
    m = rx.match(rel)
    rest = m.group("rest")
    return (rel[:len(rel) - len(rest) - 1] if rest else rel), rest


def parse_step(step):
    """(name, args) of a filter step; an error for an unknown or malformed one."""
    try:
        words = shlex.split(step)
    except ValueError as e:
        raise FsError(f"filter step '{step}': {e}")
    name, args = (words[0], words[1:]) if words else ("", [])
    ok = {"extract": all(args),
          "subdir": len(args) == 1 and bool(args[0].strip("/")),
          "strip": len(args) == 1 and args[0].isdigit() and int(args[0]) > 0,
          "include": bool(args) and all(args), "exclude": bool(args) and all(args),
          "move": len(args) == 2 and all(args), "copy": len(args) == 2 and all(args),
          "apply": len(args) == 2 and all(args), "executable": bool(args) and all(args),
          "eol": len(args) == 2 and bool(args[0]) and args[1] in EOL_MODES,
          "changelog": bool(args) and all(args),
          "convert": len(args) == 3 and all(args), "run": len(args) == 2 and all(args)}.get(name)
    if ok is None:
        raise FsError(f"unknown filter step '{step}' (known: {', '.join(STEPS)})")
    if name == "eol" and len(args) == 2 and args[1] not in EOL_MODES:
        raise FsError(f"filter step '{step}': eol takes {', '.join(EOL_MODES)}")
    if not ok:
        raise FsError(f"malformed filter step '{step}'")
    if name in ("move", "copy", "convert"):
        for p in re.findall(r"\{([^{}]*)\}", args[1]):
            if p not in PLACEHOLDERS:
                raise FsError(f"filter step '{step}': unknown placeholder {{{p}}} (known: "
                              + ", ".join(f"{{{k}}}" for k in PLACEHOLDERS) + ")")
    return name, args


def path_values(rel):
    """The placeholders {path} {dir} {parent} {name} {stem} {ext} of rel."""
    d, _, name = rel.rpartition("/")
    stem, ext = os.path.splitext(name)
    return {"path": rel, "dir": d, "parent": d.rpartition("/")[2], "name": name,
            "stem": stem, "ext": ext}


def fill(template, values, quote=False):
    """template with the placeholders in values filled in (shell-quoted
    for a command); other {...} are left as they are."""
    def value(m):
        if m.group(1) not in values:
            return m.group(0)
        return shlex.quote(values[m.group(1)]) if quote else values[m.group(1)]
    return re.sub(r"\{(\w+)\}", value, template)


def target_path(template, rel, what, rest=None):
    """Where move / copy put rel, a file or directory (with the file rest
    below it): into the directory template, under its name, if it ends with
    '/', else to the path template with its placeholders filled in.
    Relative to the filter's root."""
    values = path_values(rel)
    path = template + values["name"] if template.endswith("/") else fill(template, values)
    result = safe_path(path.lstrip("/"), what)
    if not result:
        raise FsError(f"{what}: '{rel}' gets no file name from '{template}'")
    return f"{result}/{rest}" if rest else result


@functools.lru_cache(maxsize=None)
def shell_command():
    """The shell for filter commands: ASSETSYNC_SH, sh on the PATH, or on
    Windows the sh of Git for Windows."""
    cmd = os.environ.get("ASSETSYNC_SH", "").strip()
    if cmd:
        return shlex.split(cmd)
    found = shutil.which("sh")
    if found:
        return [found]
    if os.name == "nt":
        p = git(["--exec-path"], check=False)
        for base in Path(out(p) or ".").parents:
            for sh in (base / "bin" / "sh.exe", base / "usr" / "bin" / "sh.exe"):
                if sh.is_file():
                    return [str(sh)]
    raise FsError("no 'sh' found to run filter commands (Git for Windows has one) - "
                  "set ASSETSYNC_SH")


def run_command(command, values, work, what, cwd):
    """Run a filter command with sh -c in its working directory cwd, where
    {in} and {out} are - short relative names, so that tools deriving names
    from them (like xxd -i) give the same everywhere. The placeholders are
    filled in (quoted) and in the environment as ASSETSYNC_*; {root} is the
    repository's root, for its scripts."""
    values = dict(values, root=Path(work.cwd).as_posix())
    text = fill(command, values, quote=True)
    env = dict(clean_env(), **work.env, **{f"ASSETSYNC_{k.upper()}": v for k, v in values.items()})
    try:
        p = subprocess.run(shell_command() + ["-c", text], cwd=cwd, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    except OSError as e:
        raise FsError(f"{what}: cannot run the shell ({e.strerror}) - set ASSETSYNC_SH")
    if p.returncode:
        msg = (p.stderr.strip() or p.stdout.strip()).decode("utf-8", "replace").splitlines()
        raise FsError(f"{what}: command failed (exit code {p.returncode})"
                      + (f": {msg[-1]}" if msg else ""))


def collect_dir(root, what, work):
    """{path: (file, executable)} of the files a command wrote below root:
    regular files only, valid names, within the limits."""
    files = {}
    for dirpath, dirs, names in os.walk(root):
        for n in dirs + names:
            p = Path(dirpath) / n
            if p.is_symlink() or not (p.is_dir() or p.is_file()):
                raise FsError(f"{what}: '{p.relative_to(root).as_posix()}' is no regular file")
        for n in names:
            p = Path(dirpath) / n
            st = p.stat()
            work.size += st.st_size
            work.count += 1
            if work.size > MAX_EXTRACT_SIZE or work.count > MAX_EXTRACT_FILES:
                raise FsError(f"{what}: more than {MAX_EXTRACT_SIZE >> 30} GiB or "
                              f"{MAX_EXTRACT_FILES} files")
            rel = safe_path(p.relative_to(root).as_posix(), what)
            files[rel] = (p, exec_bit(st))
    return files


def materialize(files, root):
    """Write files {path: (file, executable)} below root, for a command."""
    for rel, (src, executable) in files.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        set_executable(dest, executable)


ROOT_PREFIXES = ("{root}/", "$ASSETSYNC_ROOT/", "${ASSETSYNC_ROOT}/")


def referenced_files(command, repo):
    """[(path, blob id)] of the files of the repository a command names
    (like {root}/tools/bin2c.py): part of the filter's hash, so that a
    changed script changes the filter."""
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    found = {}
    for w in words:
        prefix = next((p for p in ROOT_PREFIXES if w.startswith(p)), None)
        rel = w[len(prefix):] if prefix else ""
        if rel and "{" not in rel and not path_problem(rel) and (repo.top / rel).is_file():
            found[rel] = repo.script_blob(rel)
    return sorted(found.items())


def own_lines(steps, repo):
    """A filter's steps, with the files its commands name and their ids."""
    lines = []
    for step in steps:
        lines.append(step)
        name, args = parse_step(step)
        if name in COMMAND_STEPS and repo:
            lines += [f"  uses {p} {oid}" for p, oid in referenced_files(args[-1], repo)]
    return lines


def expand_steps(steps, filters, chain=(), repo=None):
    """The steps with the named filters they use, resolved - to check them
    and to notice changes (names left out: renaming changes nothing); with
    repo, also the files the commands name."""
    result = []
    for step in steps:
        name, args = parse_step(step)
        if name != "apply":
            result += own_lines([step], repo)
            continue
        if args[1] not in filters:
            raise FsError(f"unknown filter '{args[1]}' (in '{step}')")
        if args[1] in chain:
            raise FsError(f"filter '{args[1]}' uses itself (via {' -> '.join(chain)})")
        result += [f"apply {shlex.quote(args[0])} {{"] \
            + expand_steps(filters[args[1]], filters, chain + (args[1],), repo) + ["}"]
    return result


def used_filters(steps, filters, seen=None):
    """Names of the filters the steps use, also through other filters."""
    seen = [] if seen is None else seen
    for step in steps:
        name, args = parse_step(step)
        if name == "apply" and args[1] in filters and args[1] not in seen:
            seen.append(args[1])
            used_filters(filters[args[1]], filters, seen)
    return seen


def step_parts(step):
    """parse_step(), (None, []) for a step this version doesn't know or a
    malformed one - for listing and finding filters, which must work with
    such steps too (to see and fix them)."""
    try:
        return parse_step(step)
    except FsError:
        return None, []


def named_steps(name):
    """A named filter as steps: applied to all files."""
    return [shlex.join(["apply", "*", name])]


def runs_commands(steps):
    return any(step_parts(s)[0] in COMMAND_STEPS for s in steps)


def trust_hash(name, filters, repo):
    """What a trust is for: a filter's own steps and the files its commands
    name (filters it applies are trusted on their own)."""
    text = "\n".join(own_lines(filters[name], repo))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def trusted_values():
    """['<hash> <name>'] in the repository's own config (never committed)."""
    return config_values("assetsync.trusted", "local")


def is_trusted(repo, name, filters):
    h = trust_hash(name, filters, repo)
    return h in repo.trusted_once or any(v.split(" ", 1)[0] == h for v in trusted_values())


def set_trust(repo, name, filters, trust=True):
    """Trust (or no longer trust) the filter as it is now."""
    values = [v for v in trusted_values() if v.partition(" ")[2] != name]
    if trust:
        values.append(f"{trust_hash(name, filters, repo)} {name}")
    repo.git(["config", "--local", "--unset-all", "assetsync.trusted"], check=False)
    for v in values:
        repo.git(["config", "--local", "--add", "assetsync.trusted", v])
    config_changed()


def untrusted(repo, steps, filters):
    """Filters the steps use that run commands and are not trusted here."""
    return [n for n in used_filters(steps, filters)
            if runs_commands(filters[n]) and not is_trusted(repo, n, filters)]


def show_commands(name, filters, repo, indent="  "):
    for step in filters[name]:
        kind, args = parse_step(step)
        if kind in COMMAND_STEPS:
            print(f"{indent}{step}")
            for p, _ in referenced_files(args[-1], repo):
                print(f"{indent}  (runs {p} of this repository)")


def ask(question):
    """A yes from the user on a terminal (end of input counts as no -
    Windows takes the NUL device for a terminal)."""
    try:
        return input(question).strip().lower() in ("y", "yes")
    except EOFError:
        print()
        return False


def ensure_trusted(repo, steps, filters):
    """The filters whose commands may run for steps: all they use - if
    those that run commands are trusted, or ASSETSYNC_TRUST=all, or the
    user trusts them now (asked on a terminal). Else an error."""
    missing = untrusted(repo, steps, filters)
    if missing and os.environ.get("ASSETSYNC_TRUST", "").strip().lower() != "all":
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise FsError(f"filter {and_list(missing)} run{'s' if len(missing) == 1 else ''} "
                          "commands and isn't trusted in this repository yet - check with 'git "
                          f"assetsync filter trust', then trust with 'git assetsync filter trust {missing[0]}'")
        for name in missing:
            print(f"filter {name} runs commands:")
            show_commands(name, filters, repo)
            if not ask(f"Trust filter {name} in this repository? [y/N] "):
                raise FsError(f"filter {name} not trusted - check with 'git assetsync filter trust', "
                              f"then trust with 'git assetsync filter trust {name}'")
            if repo.dry_run:          # -n: asked as without, but not kept
                repo.trusted_once.add(trust_hash(name, filters, repo))
            else:
                set_trust(repo, name, filters)
    return set(used_filters(steps, filters))


def changelog_text(data):
    """Text of a file a changelog step reads, None if it isn't text: UTF-8
    (a BOM dropped), else Windows-1252; UTF-16 only with a BOM. Never an
    error."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):        # UTF-16 (Windows editors)
        return data.decode("utf-16", "replace")
    if b"\0" in data:
        return None
    try:   # a character cut off where reading stopped (CHANGELOG_MAX) is no error
        return codecs.getincrementaldecoder("utf-8-sig")().decode(
            data, final=len(data) < CHANGELOG_MAX)
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


# all bytes but the non-printable ones of git's text detection (deleted
# with bytes.translate to count those)
PRINTABLE = bytes(c for c in range(256)
                  if not (c < 32 and c not in (8, 9, 10, 12, 13, 27) or c == 127))


def looks_binary(data):
    """Is this not text - as git decides for text=auto: a NUL, a CR not
    before an LF, or more than one non-printable byte in 128."""
    if b"\0" in data or data.count(b"\r") != data.count(b"\r\n"):
        return True
    nonprintable = len(data.translate(None, PRINTABLE))
    if data.endswith(b"\x1a"):         # a DOS end of file
        nonprintable -= 1
    printable = len(data) - nonprintable - data.count(b"\n") - data.count(b"\r")
    return (printable >> 7) < nonprintable


def run_steps(files, steps, work, filters=None, chain=(), report=None):
    """Apply the filter steps to {path: (file, executable)}; filters: the
    named filters {name: steps}, for 'apply' steps. A step that matches no
    files does nothing; only a filter that leaves no files at all is an
    error (checked_result), and one whose results would replace each other.
    report(step, text): told what each step did (filter test)."""
    filters = filters or {}
    for step in steps:
        name, args = parse_step(step)
        before, info = len(files), None
        if name in ("move", "copy"):
            rx = glob_regex(args[0])
            matched = sorted(r for r in files if rx.match(r))
            info = (f"{plural(len(matched), 'file')} {'moved' if name == 'move' else 'copied'}"
                    if matched else "no files match")
            moved = set() if name == "copy" else set(matched)
            rest = {r: v for r, v in files.items() if r not in moved}
            new, origin = {}, {}
            for r in matched:         # what matched moves: a file, or a directory as a whole
                item, below = matched_item(rx, r)
                t = target_path(args[1], item, f"{work.what}: '{step}'", below)
                if t in new:
                    raise FsError(f"{work.what}: '{step}': '{origin[t]}' and '{r}' would both "
                                  f"become '{t}'")
                if t in rest:
                    raise FsError(f"{work.what}: '{step}': '{r}' would replace '{t}'")
                new[t], origin[t] = files[r], r
            rest.update(new)
            files = rest
        elif name == "apply":
            pattern, fname = args
            if fname not in filters:
                raise FsError(f"{work.what}: unknown filter '{fname}'")
            if fname in chain:
                raise FsError(f"{work.what}: filter '{fname}' uses itself")
            rx = glob_regex(pattern)
            subset = {r: v for r, v in files.items() if rx.match(r)}
            if not subset:
                if report:
                    report(step, "no files match")
                continue
            rest = {r: v for r, v in files.items() if r not in subset}
            outer, work.what = work.what, f"{work.what} filter {fname}"
            try:
                result = run_steps(subset, filters[fname], work, filters, chain + (fname,))
            finally:
                work.what = outer
            for r, v in result.items():
                if r in rest:
                    raise FsError(f"{work.what}: '{step}': its '{r}' collides with a file "
                                  "outside the filter")
                rest[r] = v
            files = rest
            info = f"{len(subset)} of {plural(before, 'file')} -> {plural(len(result), 'file')}"
        elif name in COMMAND_STEPS:
            fname = chain[-1] if chain else None
            if fname not in work.trusted:
                raise FsError(f"{work.what}: '{step}': filter {fname} is not trusted")
            what = f"{work.what}: '{step}'"
            if name == "run":
                # the matching files into {in}; what it writes to {out} replaces them
                rx = glob_regex(args[0])
                subset = {r: v for r, v in files.items() if rx.match(r)}
                if not subset:
                    if report:
                        report(step, "no files match")
                    continue
                d = work.new_dir()
                materialize(subset, d / "in")
                (d / "out").mkdir()
                run_command(args[1], {"in": "in", "out": "out"}, work, what, d)
                rest = {r: v for r, v in files.items() if r not in subset}
                for r, v in collect_dir(d / "out", what, work).items():
                    if r in rest:
                        raise FsError(f"{what}: its '{r}' collides with a file it wasn't given")
                    rest[r] = v
                files = rest
                if report:
                    report(step, f"{len(subset)} of {plural(before, 'file')} -> "
                                 f"{plural(len(files) - before + len(subset), 'file')}")
                continue
            pattern, target, command = args
            rx = glob_regex(pattern)
            matched = sorted(r for r in files if rx.match(r))
            info = f"{plural(len(matched), 'file')} converted" if matched else "no files match"
            converted = set(matched)
            rest = {r: v for r, v in files.items() if r not in converted}
            new, origin = {}, {}
            for r in matched:
                values = path_values(r)
                into_dir = target.endswith("/")
                t = fill(target.rstrip("/") if into_dir else target, values).lstrip("/")
                t = safe_path(t, what) or ""
                if not into_dir and not t:
                    raise FsError(f"{what}: '{r}' gets no file name from '{target}'")
                # {in} and {out}: names in the command's working directory
                d = work.new_dir()
                materialize({values["name"]: files[r]}, d)
                if into_dir:
                    out_name = "out" if values["name"] != "out" else "out.d"
                else:
                    out_name = t.rpartition("/")[2]
                    if out_name.lower() == values["name"].lower():   # also on case-
                        out_name = f"out/{out_name}"                 # insensitive disks
                outp = d / out_name
                (outp if into_dir else outp.parent).mkdir(parents=True, exist_ok=True)
                run_command(command, dict(values, **{"in": values["name"], "out": out_name}),
                            work, f"{what}: {r}", d)
                if into_dir:
                    result = {f"{t}/{k}" if t else k: v
                              for k, v in collect_dir(outp, f"{what}: {r}", work).items()}
                elif outp.is_file() and not outp.is_symlink():
                    result = {t: (outp, exec_bit(outp.stat()))}
                else:
                    raise FsError(f"{what}: {r}: the command wrote no file {{out}}")
                for k, v in result.items():
                    if k in new:
                        raise FsError(f"{what}: '{origin[k]}' and '{r}' would both give '{k}'")
                    if k in rest:
                        raise FsError(f"{what}: '{r}' would give '{k}', which is already there")
                    new[k], origin[k] = v, r
            rest.update(new)
            files = rest
        elif name == "extract":
            rxs = [glob_regex(a) for a in args]
            archives = {r: v for r, v in files.items() if not rxs or any(x.match(r) for x in rxs)}
            if not archives:
                info = "no files match"
            else:
                rest = {r: v for r, v in files.items() if r not in archives}
                for r, v in extract_all(archives, work, f"{work.what}: '{step}'").items():
                    add_member(rest, r, v, f"{work.what}: '{step}'")
                files = rest
                info = (f"{plural(len(archives), 'archive')} -> "
                        f"{plural(len(files) - before + len(archives), 'file')}")
        elif name == "changelog":
            # reads only: the text goes into the commit message of pull
            rxs = [glob_regex(a) for a in args]
            matched = sorted(r for r in files if any(x.match(r) for x in rxs))
            skipped = 0
            for r in matched:
                with open(files[r][0], "rb") as f:
                    data = f.read(CHANGELOG_MAX)
                text = changelog_text(data)
                if text is None:
                    skipped += 1
                else:
                    work.changelog.append((r, text))
            info = (f"{plural(len(matched) - skipped, 'file')} read"
                    + (f", {skipped} skipped (not text)" if skipped else "")
                    if matched else "no files match")
        elif name == "subdir":
            sub = args[0].strip("/") + "/"
            files = {r[len(sub):]: v for r, v in files.items() if r.startswith(sub)}
        elif name == "strip":
            # files with fewer than n directories are left out (as tar does)
            n, new = int(args[0]), {}
            for r, v in files.items():
                parts = r.split("/")
                if len(parts) > n:
                    add_member(new, "/".join(parts[n:]), v, f"{work.what}: '{step}'")
            files = new
        elif name == "executable":
            # an asset itself never is: the matching files become executable
            rxs = [glob_regex(a) for a in args]
            matched = {r for r in files if any(x.match(r) for x in rxs)}
            files = {r: (v[0], True) if r in matched else v for r, v in files.items()}
            info = f"{plural(len(matched), 'file')} executable" if matched else "no files match"
        elif name == "eol":
            # line endings of the matching text files (binary ones stay, as
            # for git's text=auto); native: those of the platform, whatever
            # git's settings - for the steps after it
            native = "crlf" if os.name == "nt" else "lf"
            rx, to = glob_regex(args[0]), native if args[1] == "native" else args[1]
            matched = sorted(r for r in files if rx.match(r))
            changed = binary = 0
            files = dict(files)
            for r in matched:
                src, executable = files[r]
                data = Path(src).read_bytes()
                if looks_binary(data):
                    binary += 1
                    continue
                new = data.replace(b"\r\n", b"\n")
                if to == "crlf":
                    new = new.replace(b"\n", b"\r\n")
                if new != data:
                    files[r] = (work.replace(new), executable)
                    changed += 1
            info = (f"{changed} of {plural(len(matched), 'file')} to {to.upper()}"
                    + (f", {binary} binary left as is" if binary else "")
                    if matched else "no files match")
        else:
            rxs = [glob_regex(a) for a in args]
            files = {r: v for r, v in files.items()
                     if any(x.match(r) for x in rxs) == (name == "include")}
        if report:
            if info is None:
                info = (plural(before, "file") if len(files) == before
                        else f"{before} -> {plural(len(files), 'file')}")
            report(step, info)
    if chain:            # a named filter: may leave nothing of its part
        return files
    return checked_result(files, work.what)


def checked_result(files, what):
    """The files a filter gives for an entry: some, and none that differ
    only in case."""
    if not files:
        raise FsError(f"{what}: the filter leaves no files")
    seen = {}
    for r in files:
        other = seen.setdefault(r.lower(), r)
        if other != r:
            raise FsError(f"{what}: '{other}' and '{r}' differ only in case")
    return files


def filter_hash(steps, filters, repo=None):
    """Recorded with an entry, to notice a changed filter - also of a named
    filter it uses, or of a script its commands run (None: no filter)."""
    if not steps:
        return None
    text = "\n".join(expand_steps(steps, filters, (), repo))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def entry_files(origin, release, assets, steps, filters, work):
    """The files an entry gets: {path: (file, executable)} after the filter,
    and the digest of its assets."""
    files, pairs = {}, []
    for a in assets:
        rel = safe_path(a.name, f"{work.what}: asset")
        path, digest = get_asset(origin, release, a)
        add_member(files, rel, (path, False), work.what)
        pairs.append((a.name, digest))
    return run_steps(files, steps, work, filters), assets_digest(pairs)


class Context:
    """Creates platform clients and caches the release selection of each
    source, so a run asks the platform once per source."""

    def __init__(self, args):
        self.fetch = not getattr(args, "no_fetch", False)
        self.override = None      # pull/diff --release: this rule instead of the source's
        self._selected = {}

    def release(self, url, spec, override=True):
        """(origin, selected release) for a source URL and its selection keys
        (with override: the --release rule of pull/diff instead of its own)."""
        rule = self.override if override and self.override else spec.get("release")
        key = (norm_url(url), spec.get("type"), rule, is_true(spec.get("prerelease")))
        if key not in self._selected:
            origin = platform_of(url, spec.get("type"))
            try:
                self._selected[key] = origin, select_release(
                    origin, rule, is_true(spec.get("prerelease")))
            except FsError as e:
                self._selected[key] = e
        result = self._selected[key]
        if isinstance(result, FsError):
            raise result
        return result


# --------------------------------------------------------------------------
# this repository
# --------------------------------------------------------------------------

def remove_tree(path):
    """shutil.rmtree, also for read-only files (git's objects, on Windows);
    what can't be removed stays."""
    def retry(func, p, *_):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=retry)
        else:
            shutil.rmtree(path, onerror=retry)    # pyright: ignore[reportDeprecated]
    except OSError:
        pass


OBJECT_VARS = ("GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES")


class Repo:
    scratch_dir = None      # see scratch()
    notes_limits = None     # see notes_limits()

    def __init__(self):
        # one git command for where everything is
        p = git(["rev-parse", "--show-toplevel", "--absolute-git-dir", "--git-path", "objects"],
                check=False)
        lines = p.stdout.decode("utf-8", "replace").splitlines()
        if p.returncode or len(lines) != 3:
            raise FsError("not inside a Git working tree")
        self.top = Path(lines[0]).resolve()
        self.gitdir = Path(lines[1]).resolve()
        self.objects = Path.cwd() / lines[2]      # relative to the current directory
        # shell aliases run in the top-level dir and pass the original
        # subdirectory in GIT_PREFIX. Resolved like top (git names it by its
        # real path): run directly, the current directory may be reached
        # through a subst drive, junction or symlink (Windows keeps that name).
        prefix = os.environ.get("GIT_PREFIX")
        self.base = (Path.cwd() / prefix if prefix else Path.cwd()).resolve()
        self.trees = {}           # see tree_entries(): {tree: its entries}
        self.scripts = {}         # see script_blob()
        self.known_trees = {}     # see has_tree(): {tree: whether it is here}
        self.heads = {}           # see head_entry(): {path: (mode, type, id) | None}
        self.layers = {}          # see registry(): {layer: its Registry}
        self.rows_checked = False     # see Registry(): the index has no conflict there
        self.index_changes = None     # see staged()
        self.diffs = None         # see prefetch(): (paths asked, files differing from HEAD)
        self.work = {}            # see worktree_items(): {path: (mode, id) | None}
        self.now = {}             # see items_match_base(): {(blob, path): stored_now()}
        self.pointers = {}        # see lfs_pointers()
        self.missing = set()
        # -n: only writing is left out - a base built again isn't kept, a
        # filter trusted on the terminal only for this run (trusted_once)
        self.dry_run = False
        self.trusted_once = set()

    def git(self, args, **kw):
        return git(args, cwd=self.top, **kw)

    def registry(self, layer):
        """The registry as HEAD ('head') or the index ('index') has it, read
        once per run."""
        if layer not in self.layers:
            self.layers[layer] = Registry(self, layer)
        return self.layers[layer]

    def user_path(self, s):
        return (self.base / s).resolve()

    def rel(self, path):
        try:
            return Path(os.path.relpath(Path(path).resolve(), self.top)).as_posix()
        except ValueError:            # Windows: another drive
            raise FsError(f"'{path}' is outside the repository")

    def prefetch(self, entries):
        """For commands that look at many entries {path: (a directory?, its
        base)}: what HEAD has at their paths, whether the base trees of
        directories are here, which of their files differ from HEAD, and how
        those files would be stored - a few git commands for all instead of
        some per entry (head_entry(), has_tree(), changed_files(),
        worktree_items() then use them)."""
        rels = [r for r in entries if "\n" not in r]
        if not rels:
            return
        self.heads.update(dict.fromkeys(rels))
        for part in chunks(rels):
            p = self.git(["ls-tree", "-z", "HEAD", "--"] + [tree_path(r) for r in part],
                         check=False)
            for info, path in ls_items(p.stdout):
                if path in self.heads:
                    self.heads[path] = tuple(info)
        trees = list(dict.fromkeys(b for r in rels for d, b in [entries[r]] if d and b))
        if trees:
            p = self.git(["cat-file", "--batch-check=%(objecttype)"], check=False,
                         data="".join(f"{t}\n" for t in trees).encode("utf-8"))
            lines = p.stdout.decode("utf-8", "replace").splitlines()
            if len(lines) == len(trees):
                self.known_trees.update((t, kind == "tree") for t, kind in zip(trees, lines))
        changed = set()
        for part in chunks(rels):
            p = self.git(["diff", "--name-only", "--no-renames", "-z", "HEAD", "--"]
                         + [lit(r) for r in part], check=False)
            if p.returncode:
                return
            changed.update(p.stdout.decode("utf-8", "replace").split("\0"))
        self.diffs = (set(rels), changed - {""})
        # the files that may differ from HEAD (changed, not in HEAD): stored
        # as git add would, all at once
        maybe = []
        for r in rels:
            is_dir, base = entries[r]
            paths = [f"{r}/{n}" for n in self.tree_names(base)] \
                if is_dir and base and self.has_tree(base) else [] if is_dir else [r]
            head = self.heads.get(r)
            committed = {f"{r}/{p}" for _, k, _, p in self.tree_entries(head[2]) if k == "blob"} \
                if is_dir and head and head[1] == "tree" else \
                {r} if head and head[1] == "blob" else set()
            # a [file]: always read (stat data can miss a change, see
            # worktree_items()); a directory's files where git sees a change
            maybe += [p for p in paths if not is_dir or p in self.diffs[1] or p not in committed]
        self.worktree_items(maybe)

    def head_entry(self, rel):
        """(mode, type, id) of what HEAD has at rel, None if nothing."""
        if rel not in self.heads:
            p = self.git(["ls-tree", "-z", "HEAD", "--", tree_path(rel)], check=False)
            self.heads[rel] = next((tuple(info) for info, path in ls_items(p.stdout)
                                    if path == rel), None)
        return self.heads[rel]

    def worktree_blob(self, path):
        """Blob id of the (clean-filtered) working tree file, None if missing.
        For a file tracked in LFS here, this is the id of its LFS pointer."""
        rel = self.rel(path)
        if rel in self.work:
            return (self.work[rel] or (None, None))[1]
        if not path.is_file():
            return None
        return out(self.git(["hash-object", f"--path={rel}", str(path)]))

    def forget(self, rel):
        """The working tree file rel changes: what is known about it goes."""
        self.work.pop(rel, None)
        self.index_changes = None             # the index changes too
        if self.diffs:
            self.diffs[0].discard(rel)

    def script_blob(self, rel):
        """worktree_blob() of a script a filter runs - once per run, for all
        entries using it."""
        if rel not in self.scripts:
            self.scripts[rel] = self.worktree_blob(self.top / rel)
        return self.scripts[rel]

    def add_file(self, path, rel):
        """Store a file as `git add` would store it at rel (eol normalization,
        LFS clean filter per .gitattributes); returns the blob id."""
        return out(self.git(["hash-object", "-w", f"--path={rel}", str(path)]))

    def attributes_into(self, root, paths):
        """Copy the repository's .gitattributes files along these paths into
        root, a temporary working tree, so that git converts there as here."""
        attrs = {"/".join(path.split("/")[:i] + [".gitattributes"])
                 for path in paths for i in range(path.count("/") + 1)}
        for a in sorted(attrs - set(paths)):
            if (self.top / a).is_file():
                (root / a).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.top / a, root / a)

    def lfs_pointers(self, oids):
        """{blob: lfs_pointer()} of those of these blobs that are Git LFS
        pointers (missing ones aren't) - two git commands for all; noted in
        self.pointers, for lfs_pointer_of()."""
        oids = sorted(set(oids) - set(self.pointers) - self.missing)
        found = {}
        if not oids:
            return found
        p = self.git(["cat-file", "--batch-check=%(objectname) %(objectsize)"],
                     data="".join(f"{o}\n" for o in oids).encode("utf-8"))
        sizes = {w[0]: int(w[1]) for w in (line.split() for line in out(p).splitlines())
                 if len(w) == 2 and w[1].isdigit()}
        self.pointers.update(dict.fromkeys(sizes))
        self.missing.update(set(oids) - set(sizes))     # not stored (yet: see stored())
        small = [o for o, size in sizes.items() if size < 1024]
        if not small:
            return found
        data = self.git(["cat-file", "--batch"], data="".join(f"{o}\n" for o in small)
                        .encode("utf-8")).stdout
        pos = 0
        while pos < len(data):
            end = data.index(b"\n", pos)
            oid, _, size = data[pos:end].decode().split(" ")
            ptr = lfs_pointer(data[end + 1:end + 1 + int(size)])
            if ptr:
                found[oid] = self.pointers[oid] = ptr
            pos = end + 1 + int(size) + 1
        return found

    def lfs_pointer_of(self, oid):
        """lfs_pointer() of a blob (None: not a pointer, or not stored)."""
        if oid not in self.pointers:
            self.lfs_pointers([oid])
        return self.pointers.get(oid)

    def stored_now(self, pairs):
        """as_local() of many blobs at once: {(blob, path): the id its content
        gets when stored at path now}. Checked out with the filters into a
        temporary working tree (with the .gitattributes of the repository)
        and added again there - a few git commands for all, not some per
        file. LFS pointers go one by one, as as_local() resolves them."""
        pairs = sorted(set(pairs))
        result = {}
        count = Counter(path for _, path in pairs)
        single = [(o, p) for o, p in pairs if count[p] > 1]     # one blob per path
        batch = [x for x in pairs if x not in single]
        if len(batch) < 3:
            single, batch = single + batch, []
        pointers = self.lfs_pointers(o for o, _ in batch)
        single += [x for x in batch if x[0] in pointers]
        batch = [x for x in batch if x[0] not in pointers]
        for oid, path in single:
            result[(oid, path)] = self.as_local(self.read_content(oid, path), path)
        if batch:
            with tempfile.TemporaryDirectory(prefix="assetsync-tree-") as td:
                self.attributes_into(Path(td), [p for _, p in batch])
                with self.temp_index() as env:
                    self.git(["update-index", "-z", "--index-info"], env=env,
                             data="".join(f"100644 {o}\t{p}\0" for o, p in batch).encode("utf-8"))
                    self.git(["--work-tree", td, "checkout-index", "-a", "-f"], env=env)
                with self.temp_index() as env:      # a new one: all read again, not by stat
                    ids = self.add_in(td, env, [p for _, p in batch])
            for oid, path in batch:
                result[(oid, path)] = ids[path]
        return result

    def add_files(self, files):
        """add_file() for many files at once: {path in the repository: file}
        -> {path: blob id}. One `git add` in a temporary working tree that
        has the repository's .gitattributes files along these paths (line
        endings, LFS as here), instead of a process per file."""
        if len(files) < 4:
            return {path: self.add_file(src, path) for path, src in files.items()}
        with tempfile.TemporaryDirectory(prefix="assetsync-tree-") as td, \
                self.temp_index() as env:
            root = Path(td)
            self.attributes_into(root, files)
            for path, src in files.items():
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.link(src, dest)
                except OSError:
                    shutil.copyfile(src, dest)
            return self.add_in(td, env, sorted(files))

    def add_in(self, td, env, paths):
        """{path: blob id} of these files of the temporary working tree td,
        added to the temporary index of env (git add -f: ignored ones too)."""
        self.git(["--work-tree", td, "add", "-f", "--pathspec-from-file=-",
                  "--pathspec-file-nul"], env=env,
                 data="\0".join(lit(p) for p in paths).encode("utf-8"))
        listing = self.git(["ls-files", "-s", "-z"], env=env).stdout
        return {path: info[1] for info, path in ls_items(listing)}

    def read_blob(self, oid):
        return self.git(["cat-file", "blob", oid]).stdout

    def read_content(self, oid, rel):
        """Actual content of a blob of this repo: LFS pointers are resolved."""
        data = self.read_blob(oid)
        if lfs_pointer(data):
            data = lfs_smudge(self.git, data, rel, "this repository")
        return data

    def store(self, content):
        return out(self.git(["hash-object", "-w", "--stdin", "--no-filters"], data=content))

    def checkout_form(self, oid, rel):
        """A blob as `git checkout` writes it to rel (eol conversion, smudge
        filters per .gitattributes / core.autocrlf)."""
        return self.git(["cat-file", "--filters", f"--path={rel}", oid]).stdout

    def to_worktree(self, content, rel):
        """Normalized content in this repo's working tree form."""
        return self.checkout_form(self.store(content), rel)

    def as_local(self, content, rel):
        """Blob id normalized content gets when stored at rel now, i.e. after
        checkout and checkin conversion with the current .gitattributes."""
        work = self.to_worktree(content, rel)
        return out(self.git(["hash-object", "-w", f"--path={rel}", "--stdin"], data=work))

    @contextmanager
    def scratch(self):
        """Commands that only look (status, diff, ...) compute object ids by
        storing things - meanwhile git writes new objects into a temporary
        object directory, removed afterwards, and reads the repository's
        own as alternates: the repository doesn't change."""
        if self.scratch_dir:
            yield
            return
        objects = self.objects
        saved = {k: os.environ.get(k) for k in OBJECT_VARS}
        td = tempfile.mkdtemp(prefix="assetsync-objects-")
        os.environ["GIT_OBJECT_DIRECTORY"] = td
        alternates = saved[OBJECT_VARS[1]]
        os.environ["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = os.pathsep.join(
            [str(objects)] + ([alternates] if alternates else []))
        self.scratch_dir = td
        start = time.time()
        try:
            yield
        finally:
            try:
                self.drop_lfs_objects(td, start)
            except (FsError, OSError):
                pass
            self.scratch_dir = None
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            remove_tree(td)

    def drop_lfs_objects(self, td, since):
        """Git LFS keeps what it cleans in its own store, which scratch()
        doesn't redirect: the content of pointers stored only in td (new
        here), if written since then, goes again."""
        oids = [d.name + f.name for d in Path(td).iterdir() if len(d.name) == 2
                for f in d.iterdir()]
        self.lfs_pointers(oids)
        new = [self.pointers[o][0] for o in oids if self.pointers.get(o)]
        if not new:
            return
        store = config_get("lfs.storage")
        common = Path(out(self.git(["rev-parse", "--git-common-dir"])))
        store = (self.top / common) / (store or "lfs")      # relative: to the git dir
        for oid in new:
            path = store / "objects" / oid[:2] / oid[2:4] / oid
            if path.is_file() and path.stat().st_mtime >= since - 2:
                path.unlink()

    @contextmanager
    def real(self):
        """Within scratch(): objects that must stay (a base tree kept with
        keep_tree) are written to the repository after all."""
        if not self.scratch_dir:
            yield
            return
        td, self.scratch_dir = self.scratch_dir, None
        inside = {k: os.environ.get(k) for k in OBJECT_VARS}
        for k in OBJECT_VARS:
            os.environ.pop(k, None)
        try:
            yield
        finally:
            for k, v in inside.items():
                if v is not None:
                    os.environ[k] = v
            self.scratch_dir = td

    @contextmanager
    def temp_index(self):
        """Environment for git commands on a temporary, empty index."""
        with tempfile.TemporaryDirectory(prefix="assetsync-") as td:
            yield dict(os.environ, GIT_INDEX_FILE=str(Path(td) / "index"))

    def make_tree(self, entries):
        """Tree object with the given (mode, id, path) entries, via a
        temporary index."""
        with self.temp_index() as env:
            if entries:
                data = "".join(f"{m} {o}\t{p}\0" for m, o, p in entries)
                self.git(["update-index", "-z", "--add", "--index-info"],
                         data=data.encode("utf-8"), env=env)
            return out(self.git(["write-tree"], env=env))

    def tree_entries(self, tree):
        """[(mode, type, id, path)] of all entries below a tree (each tree
        listed once: objects don't change)."""
        if tree not in self.trees:
            p = self.git(["ls-tree", "-r", "-z", tree])
            self.trees[tree] = [(*info, path) for info, path in ls_items(p.stdout)]
        return self.trees[tree]

    def staged(self):
        """{path: (mode, blob) | None (a deletion)} of what is staged - the
        index where it differs from HEAD; one git command per run."""
        if self.index_changes is None:
            args = ["diff-index", "--cached", "--raw", "-z", "--no-renames"]
            p = self.git(args + ["HEAD"], check=False)
            if p.returncode and self.git(["rev-parse", "-q", "--verify", "HEAD"],
                                         check=False).returncode:
                # no commit yet: all is staged
                p = self.git(args + [out(self.git(["mktree"], data=b""))], check=False)
            words = p.stdout.decode("utf-8", "replace").split("\0") if not p.returncode else []
            self.index_changes = {
                path: None if info.split()[4] == "D" else (info.split()[1], info.split()[3])
                for info, path in zip(words[0::2], words[1::2]) if info.startswith(":")}
        return self.index_changes

    def changed_files(self, rel):
        """Paths at or below rel whose working tree file differs from HEAD
        (tracked files)."""
        if self.diffs and rel in self.diffs[0]:
            return {c for c in self.diffs[1] if c == rel or c.startswith(rel + "/")}
        p = self.git(["diff", "--name-only", "--no-renames", "-z", "HEAD", "--", lit(rel)],
                     check=False)
        return set(p.stdout.decode("utf-8", "replace").split("\0")) - {""}

    def content_id(self, oid, rel):
        """Blob id of the actual content (differs from oid for an LFS pointer)."""
        if not self.lfs_pointer_of(oid):
            return oid
        return self.store(self.read_content(oid, rel))

    def index_items(self, *rels):
        """[(mode, id, path)] of the files at or below these paths in the
        index (a git command per 100 of them)."""
        items = []
        for part in chunks(rels):
            p = self.git(["ls-files", "-s", "-z", "--"] + [lit(r) for r in part])
            items += [(info[0], info[1], path) for info, path in ls_items(p.stdout)]
        return items

    def worktree_items(self, paths):
        """{path: (mode, id)} of these working tree files as `git add` would
        stage them (none for a path with no file): their content read - one
        hash-object for all, with the filters of each path; not trusting
        stat data, which can't tell a file changed in the same second with
        the same size - and the mode as git add takes it: the executable
        bit, with core.filemode = false the index's (new files 100644). In
        scratch() the contents are stored, for diff. Each path once per run
        (see forget())."""
        todo = sorted(p for p in set(paths) if p not in self.work)
        self.work.update(dict.fromkeys(todo))
        files = [p for p in todo if (self.top / p).is_file()]
        if files:
            p = self.git(["hash-object", "--stdin-paths"] + (["-w"] if self.scratch_dir else []),
                         data="".join(f"{f}\n" for f in files).encode("utf-8"))
            ids = p.stdout.decode("utf-8", "replace").split()
            stat_bit = config_bool("core.filemode", True)
            index = {} if stat_bit else {path: mode for mode, _, path in self.index_items(".")}
            for f, oid in zip(files, ids):
                if stat_bit:
                    mode = git_mode(os.stat(self.top / f).st_mode & 0o100)
                else:
                    mode = index.get(f, "100644")
                self.work[f] = (mode, oid)
        return {p: self.work[p] for p in paths if self.work.get(p)}

    def has_tree(self, oid):
        if oid not in self.known_trees:
            self.known_trees[oid] = self.git(["cat-file", "-e", f"{oid}^{{tree}}"],
                                             check=False).returncode == 0
        return self.known_trees[oid]

    def keep_tree(self, tree):
        """Keep the base tree of a directory entry in this clone, safe from
        `git gc`: refs/assetsync/base/<tree> (never pushed)."""
        self.git(["update-ref", f"refs/assetsync/base/{tree}", tree])
        self.known_trees[tree] = True

    def tree_names(self, tree):
        """Paths of the files below a tree."""
        return [path for _, kind, _, path in self.tree_entries(tree) if kind == "blob"]

    def dir_files(self, *rels):
        """Files in the working tree at or below these paths that git sees:
        tracked and untracked ones, not ignored ones (one git command per 100
        of them)."""
        names = {}
        for part in chunks(rels):
            p = self.git(["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--"]
                         + [lit(r) for r in part])
            names.update(dict.fromkeys(n for n in p.stdout.decode("utf-8", "replace").split("\0") if n))
        return [n for n in names if (self.top / n).is_file()]

    def fix_eol(self, path):
        """Rewrite a file we wrote (LF; git config -f too) in working tree
        form - all of it, as git checkout writes it (.gitattributes,
        core.autocrlf) - so git add doesn't warn about it."""
        data = path.read_bytes()
        conv = self.to_worktree(data.replace(b"\r\n", b"\n"), self.rel(path))
        if conv != data:
            path.write_bytes(conv)


# --------------------------------------------------------------------------
# .git-assetsync
# --------------------------------------------------------------------------

SECTIONS = ("source", "file", "dir", "filter")
# kinds of entries: their section and the key of their base
BASE_KEY = {"file": "blob", "dir": "tree"}
# keys of an entry that select its release
SPEC_KEYS = ("release", "prerelease")


@functools.lru_cache(maxsize=None)
def split_words(key, value):
    """The patterns of the value of key (asset, exclude-asset): separated by
    blanks, quoted like in a shell ('my file'; git config itself removes
    "..." before) - read with shlex.split, written with shlex.join (as
    filter steps and git-filesync's include / exclude). A tuple: cached."""
    try:
        words = tuple(shlex.split(value or ""))
        if not all(words):
            raise ValueError("a pattern must not be empty")
    except ValueError as e:
        raise FsError(f"cannot read {key} = {value}: {e} - correct it with "
                      "'git assetsync edit'") from None
    return words


def asset_patterns(values):
    """The asset patterns of an entry (its values): none given, none - but
    without sourcecode too: '*', all (as written before 0.30.0)."""
    words = list(split_words("asset", values.get("asset")))
    return words or ([] if values.get("sourcecode") else ["*"])


def entry_patterns(entry, key):
    """The patterns of an entry's asset or exclude-asset; None if unreadable."""
    try:
        return asset_patterns(entry.v) if key == "asset" else \
            list(split_words(key, entry.v.get(key)))
    except FsError:
        return None


def patterns_text(entry, key):
    """The patterns of an entry's asset or exclude-asset as shown: quoted as
    in a shell ('' for none); an unreadable value as it is."""
    patterns = entry_patterns(entry, key)
    return entry.v.get(key, "") if patterns is None else shlex.join(patterns)


def asset_option(args):
    """The asset patterns of add and filter test --source: those of --asset
    (default: '*', all); --no-asset: none - only with --sourcecode."""
    if args.no_asset and not args.sourcecode:
        raise FsError("--no-asset without --sourcecode takes nothing - give --asset")
    return [] if args.no_asset else given_patterns(args.asset) if args.asset else ["*"]


def given_patterns(patterns, option="--asset"):
    """The patterns of --asset PATTERN (repeated; None: none), each once."""
    if not all(patterns or []):
        raise FsError(f"{option}: a pattern must not be empty")
    return list(dict.fromkeys(patterns or []))


def parse_registry(raw):
    """{section: {subsection: {key: value}}} from `git config --list -z`."""
    result = {s: {} for s in SECTIONS}
    for item in raw.decode("utf-8", "replace").split("\0"):
        if not item:
            continue
        key, has_val, val = item.partition("\n")
        if not has_val:
            val = "true"     # a key without '= value' is a boolean true in git config
        sect, _, rest = key.partition(".")
        # subsections may contain dots (file paths): the key is after the last
        sub, _, name = rest.rpartition(".")
        if sect in result and sub:
            values = result[sect].setdefault(sub, {})
            if name == "step":          # the only key with several values, in order
                values.setdefault("step", []).append(val)
            else:
                values[name] = val
    return result


def registry_entries(parsed):
    """({path: values}, {path: kind}) of the [file] and [dir] sections; a
    path in both is taken as [dir] and reported by its entry."""
    entries, kinds = {}, {}
    for kind in ("file", "dir"):
        for rel, values in parsed[kind].items():
            if rel in entries:
                kinds[rel] = "both"
            else:
                kinds[rel] = kind
            entries[rel] = values
    return entries, kinds


def entry_spec(values, source):
    """How an entry selects its release: its release selection keys, and the
    type of its [source] (for the platform)."""
    spec = {k: values[k] for k in SPEC_KEYS if values.get(k)}
    if source.get("type"):
        spec["type"] = source["type"]
    return spec


def spec_text(spec):
    """'latest release' / 'release v1.2' / 'newest release matching tool-*'."""
    rule = spec.get("release")
    pre = " (prereleases too)" if is_true(spec.get("prerelease")) else ""
    if not rule:
        return ("newest release" if pre else "latest release") + pre
    if not is_pattern(rule):
        return f"release {rule}"
    return f"newest release matching {rule}{pre}"


def origin_text(entry):
    """Where an entry comes from, as status -v, pull -v and verify -v show it:
    'tool-*.bin from acme/tool, latest release, filter x; synced v1.2'."""
    synced = f"synced {entry.synced}" if entry.synced else "not synced yet"
    patterns, excludes = patterns_text(entry, "asset"), patterns_text(entry, "exclude-asset")
    patterns = "all assets" if patterns == "'*'" else patterns
    if entry.sourcecode:
        what = f"source code ({entry.sourcecode})" + (f" and {patterns}" if patterns else "")
    else:
        what = patterns
    # the source archive isn't an uploaded asset: excludes don't apply to it
    what += f" except {excludes}" if excludes and patterns else ""
    steps = f", filter {entry.filter}" if entry.filter else ""
    return f"{what} from {entry.name}, {spec_text(entry.spec)}{steps}; {synced}"


def prefetch_files(repo, entries):
    """repo.prefetch() for these entries."""
    repo.prefetch({e.rel: (e.is_dir, e.blob) for e in entries if not path_problem(e.rel)})


def path_problem(rel):
    """Why rel can't be a synced file, None if it can. Entries come from a
    committed file, possibly written by others: a pull must never write
    outside the working tree or into a .git directory."""
    parts = re.split(r"[/\\]", rel)
    if not rel or "\n" in rel or PureWindowsPath(rel).anchor or ".." in parts:
        return "not a path inside the working tree"
    if any(p in ("", ".") for p in parts):
        return "not a normalized path"
    if any(p.lower().rstrip(". ") == ".git" for p in parts):
        return "inside a .git directory"
    if rel == REGISTRY:
        return f"{REGISTRY} itself"
    return None


def config_items(raw):
    """{key: [values]} of `git config --list -z` output (keys as git lists
    them: section and name lower case)."""
    items = {}
    for item in raw.decode("utf-8", "replace").split("\0"):
        if item:
            key, has_val, val = item.partition("\n")
            items.setdefault(key, []).append(val if has_val else None)
    return items


CONFIG_HEADER = re.compile(r'\s*\[\s*([A-Za-z0-9.-]+)\s+"((?:[^"\\]|\\.)*)"\s*\]\s*([;#].*)?')
CONFIG_KEY = re.compile(r"\s*([A-Za-z][A-Za-z0-9-]*)\s*(=.*)?")


def config_value(value):
    """A value as git config writes it: quoted only if it has to be."""
    if value != value.strip() or any(c in value for c in ';#"\\\n\t'):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace(
            "\n", "\\n").replace("\t", "\\t") + '"'
    return value


def with_value(line, value):
    """A key line 'KEY = VALUE' with another value: its indentation, spacing
    and comment at the end stay. None if it has no '='."""
    m = re.match(r"\s*[A-Za-z][A-Za-z0-9-]*\s*=[ \t]*", line)
    if not m:
        return None
    rest, i, quoted = line[m.end():], 0, False
    while i < len(rest):          # the old value ends where a comment starts
        if rest[i] == "\\":
            i += 2
            continue
        if rest[i] == '"':
            quoted = not quoted
        elif rest[i] in ";#" and not quoted:
            break
        i += 1
    comment = rest[i:]
    before = rest[:i]
    gap = before[len(before.rstrip(" \t")):] if comment else ""
    return m.group(0) + config_value(value) + gap + comment


def edit_config(text, items, ops):
    """(new text, {key: [values]} expected) of applying ops - the arguments
    of `git config -f FILE ...`: KEY VALUE, --unset-all KEY, --add KEY VALUE,
    --remove-section S.SUB, --rename-section S.OLD S.NEW, and --set-all KEY
    VALUE... (all values of a key, where its first was) - to the text of a
    config file and its items, without running git for each. ValueError
    for what it isn't sure to do as git would (the caller then does).
    Only the lines that change are touched: comments, blank lines and the
    layout of the user's stay - a section ends with its last key, what
    follows (e.g. a comment heading the next one) isn't part of it; a
    changed line keeps its indentation, spacing and comment."""
    lines = [ln.rstrip("\r") for ln in text.split("\n")]
    items = {k: list(v) for k, v in items.items()}

    def blocks(name):
        """[start, end) of the lines of each section block NAME (sect.sub):
        from its header to its last key."""
        sect, _, sub = name.partition(".")
        found, start, last = [], None, 0
        for i, ln in enumerate(lines + ["[end]"]):
            if ln.lstrip().startswith("["):
                if start is not None:
                    found.append((start, last + 1))
                    start = None
                m = CONFIG_HEADER.fullmatch(ln)
                if ln != "[end]" and not m and i < len(lines):
                    raise ValueError(f"header {ln}")
                if m and m.group(1).lower() == sect and \
                        re.sub(r"\\(.)", r"\1", m.group(2)) == sub:
                    start = last = i
            elif ln.rstrip().endswith("\\"):
                raise ValueError("continued line")
            elif CONFIG_KEY.fullmatch(ln):
                last = i
        if len(found) > 1:
            raise ValueError(f"{name} more than once")
        return found

    def key_lines(start, end, key):
        return [i for i in range(start + 1, end)
                if (m := CONFIG_KEY.fullmatch(lines[i])) and m.group(1).lower() == key]

    def header(name):
        sect, _, sub = name.partition(".")
        return f'[{sect} "' + sub.replace("\\", "\\\\").replace('"', '\\"') + '"]'

    def append(name, key, value):
        found = blocks(name)
        line = f"\t{key} = {config_value(value)}"
        if not found:
            while lines and not lines[-1].strip():
                lines.pop()
            lines.extend([header(name), line, ""])
            return
        lines.insert(found[0][1], line)       # right after its last key
    for op in ops:
        if op[0] == "--remove-section":
            for start, end in blocks(op[1]):
                del lines[start:end]
                # no blank line twice where it was
                if 0 < start < len(lines) and not lines[start - 1].strip() and \
                        not lines[start].strip():
                    del lines[start]
            items = {k: v for k, v in items.items()
                     if not k.startswith(op[1] + ".")}
            continue
        if op[0] == "--rename-section":
            found = blocks(op[1])
            if not found or blocks(op[2]):
                raise ValueError("rename")
            at = found[0][0]       # indentation and a comment after it stay
            m = re.fullmatch(r'(\s*)\[[^"]*"(?:[^"\\]|\\.)*"\s*\](.*)', lines[at])
            lines[at] = (m.group(1) + header(op[2]) + m.group(2)) if m else header(op[2])
            old, new = op[1] + ".", op[2] + "."
            items = {(new + k[len(old):] if k.startswith(old) else k): v for k, v in items.items()}
            continue
        flag, key, value = (op[0], op[1], op[2] if len(op) > 2 else None) \
            if op[0].startswith("--") else (None, op[0], op[1])
        values = list(op[2:])
        name, _, k = key.rpartition(".")
        if not CONFIG_KEY.fullmatch(k) or "\n" in name:
            raise ValueError(key)
        k = k.lower()
        norm = name.partition(".")[0].lower() + "." + name.partition(".")[2] + "." + k
        found = blocks(name)
        idx = key_lines(found[0][0], found[0][1], k) if found else []
        if flag == "--unset-all":
            for i in reversed(idx):
                del lines[i]
            items.pop(norm, None)
        elif flag == "--add":
            append(name, k, value)
            items.setdefault(norm, []).append(value)
        elif flag == "--set-all":
            if not idx:
                for v in values:
                    append(name, k, v)
            else:
                first = lines[idx[0]]
                indent = first[:len(first) - len(first.lstrip(" \t"))] or "\t"
                for i in reversed(idx):
                    del lines[i]
                lines[idx[0]:idx[0]] = [f"{indent}{k} = {config_value(v)}" for v in values]
            if values:
                items[norm] = values
            else:
                items.pop(norm, None)
        elif flag is None:
            if len(idx) > 1:
                raise ValueError(f"{key} more than once")
            if idx:
                lines[idx[0]] = with_value(lines[idx[0]], value) or f"\t{k} = {config_value(value)}"
            else:
                append(name, k, value)
            items[norm] = [value]
        else:
            raise ValueError(flag)
    return "\n".join(lines).rstrip("\n") + "\n", items


def write_config(path, items, ops):
    """Apply ops (see edit_config) to the config file at path, its items
    those it has: edited in the text all at once, checked with one `git
    config --list` against what they should give - if that isn't it (a form
    edit_config() doesn't know), the text is put back and git config does
    them one by one. Returns the items it has then."""
    original = path.read_bytes()
    try:
        text, expected = edit_config(original.decode("utf-8"), items, ops)
        path.write_bytes(text.encode("utf-8"))
        p = git(["config", "-f", path, "--list", "-z"], check=False)
        if p.returncode or config_items(p.stdout) != expected:
            raise ValueError("not as expected")
        return expected
    except ValueError:
        path.write_bytes(original)
        for args in ops:
            if args[0] == "--set-all":        # not git's: all values of a key
                git(["config", "-f", path, "--unset-all", args[1]], check=False)
                for v in args[2:]:
                    git(["config", "-f", path, "--add", args[1], v])
            else:
                git(["config", "-f", path] + list(args))
        return config_items(git(["config", "-f", path, "--list", "-z"]).stdout)


def section_items(items, section):
    """The items of a section (section.name) - not those of others whose
    name starts with it."""
    return {k: v for k, v in items.items() if k.rpartition(".")[0] == section}


def has_entries(items):
    """Has a registry with these items anything of ours in it?"""
    return any(k.partition(".")[0] in SECTIONS for k in items)


def registry_rows(repo):
    """The index's rows (mode, id, stage, path) of the registry; an error if
    it has a merge conflict (the layers can't be told apart)."""
    rows = [r for r in out(repo.git(["ls-files", "-s", "-z", "--", lit(REGISTRY)])).split("\0")
            if r]
    if any(r.split()[2] != "0" for r in rows):
        raise FsError(f"{REGISTRY} has a merge conflict - resolve it with 'git assetsync "
                      f"edit' (or by hand, then 'git add {REGISTRY}')")
    return rows


def staged_registry(repo):
    """(mode, blob, items) of the registry in the index - blob None, items
    {} if none there; an error if it has a merge conflict."""
    rows = registry_rows(repo)
    if not rows:
        return "100644", None, {}
    mode, oid = rows[0].split()[:2]
    if "index" in repo.layers:            # read already
        return mode, oid, dict(repo.layers["index"].items)
    p = repo.git(["config", "--blob", oid, "--list", "-z"], check=False)
    if p.returncode:
        raise FsError(f"{REGISTRY} as staged: cannot parse: "
                      + p.stderr.decode("utf-8", "replace").strip())
    return mode, oid, config_items(p.stdout)


def write_staged(repo, ops, staged=None):
    """Apply ops (see edit_config) to the registry in the index (staged:
    staged_registry(), if known) - only the lines that change -, stored as
    `git add` would store such a file; nothing of ours left: removed from
    the index."""
    if not ops:
        return
    mode, oid, items = staged or staged_registry(repo)
    repo.layers.pop("index", None)        # read again when asked
    with tempfile.TemporaryDirectory(prefix="assetsync-") as td:
        path = Path(td) / "registry"
        path.write_bytes(repo.read_blob(oid) if oid else REGISTRY_HEADER.encode())
        items = write_config(path, items, ops)
        data = path.read_bytes().replace(b"\r\n", b"\n")
    if not has_entries(items):
        if oid:
            repo.git(["update-index", "--force-remove", "--", REGISTRY])
        return
    repo.git(["update-index", "--add", "--cacheinfo",
              f"{mode},{repo.as_local(data, REGISTRY)},{REGISTRY}"])


def entry_sections(reg, rel):
    """The sections an entry needs: its own, its [source], its named filter
    and the filters that one applies."""
    values = reg.files.get(rel, {})
    sections = {f"{reg.section(rel)}.{rel}"}
    if values.get("source"):
        sections.add(f"source.{values['source']}")
    name = values.get("filter")
    if name:
        try:
            names = used_filters(named_steps(name), reg.filters)
        except FsError:       # a step this version doesn't know: the filter itself
            names = [name] if name in reg.filters else []
        sections |= {f"filter.{n}" for n in names}
    return sections


class Registry:
    """The repository's .git-assetsync: [source], [file] and [dir] sections.
    files holds the entries of both kinds, kinds their kind."""

    def __init__(self, repo, layer=None):
        """layer: 'head' or 'index' - the registry as HEAD or the index has it
        (only read; empty if none there); else that of the working tree."""
        self.repo = repo
        self.path = repo.top / REGISTRY
        self.sources, self.files, self.kinds, self.filters = {}, {}, {}, {}
        self.dry_run = False      # only change the in-memory state
        self.items, self.pending = {}, []     # see flush()
        self.done, self.whole = [], set()     # see stage()
        if layer:
            blob = ("HEAD:" if layer == "head" else ":") + REGISTRY
            p = repo.git(["config", "--blob", blob, "--list", "-z"], check=False)
            if p.returncode and repo.git(["cat-file", "-e", blob], check=False).returncode:
                return            # none there (or no HEAD)
        else:
            if not repo.rows_checked:     # a merge conflict: an error (once a run)
                registry_rows(repo)
                repo.rows_checked = True
            if not self.path.exists():
                return
            p = git(["config", "-f", self.path, "--list", "-z"], check=False)
        if p.returncode:
            raise FsError(f"{REGISTRY}{' in ' + layer.replace('head', 'HEAD') if layer else ''}: "
                          "cannot parse: " + p.stderr.decode("utf-8", "replace").strip())
        parsed = parse_registry(p.stdout)
        self.items = config_items(p.stdout)
        self.sources = parsed["source"]
        self.files, self.kinds = registry_entries(parsed)
        self.filters = {n: list(v.get("step") or []) for n, v in parsed["filter"].items()}

    def section(self, rel):
        return "dir" if self.kinds.get(rel) in ("dir", "both") else "file"

    def new_entry(self, rel, kind):
        self.kinds[rel] = kind
        self.files[rel] = {}

    def overlapping(self, rel, exclude=None):
        """Entries that overlap rel: the same path, below it or above it."""
        return sorted(r for r in self.files if r != exclude and
                      (r == rel or r.startswith(rel + "/") or rel.startswith(r + "/")))

    def entries(self):
        return [Entry(self, rel) for rel in sorted(self.files)]

    def _cfg(self, *args):
        """A change of the file (git config arguments), done by flush()."""
        if not self.dry_run:
            self.pending.append(args)

    def flush(self):
        """Write the changes to the working tree (write_config), noting them
        for stage()."""
        ops, self.pending = self.pending, []
        if not ops:
            return
        self.done += ops
        if not self.path.exists():
            self.path.write_bytes(REGISTRY_HEADER.encode())
        self.items = write_config(self.path, self.items, ops)

    def set_file(self, rel, name, value):
        """Set (value None: remove) a key of a [file] or [dir]."""
        key = f"{self.section(rel)}.{rel}.{name}"
        if value is None:
            if name in self.files.get(rel, {}):
                self._cfg("--unset-all", key)
                del self.files[rel][name]
        else:
            self._cfg(key, value)
            self.files.setdefault(rel, {})[name] = value

    def find_source(self, url, exclude=None):
        """Key of the [source] with url (one per URL)."""
        for name, s in self.sources.items():
            if name != exclude and norm_url(s.get("url", "")) == norm_url(url):
                return name
        return None

    def new_source_name(self, url):
        """Unused key for a new [source]: 'owner/repo' derived from the URL,
        with a number appended if that key already belongs to another source."""
        base = repo_label(url) or "source"
        name, n = base, 2
        while name in self.sources:
            name, n = f"{base}-{n}", n + 1
        return name

    def need_filter(self, name):
        """An error if there is no filter name (None: none needed)."""
        if name and name not in self.filters:
            raise FsError(f"no filter '{name}' in {REGISTRY} - define it first with "
                          f"'git assetsync filter add {name} ...'")

    def source_name(self, url):
        """Key of the [source] with url, or the key a new one would get."""
        return self.find_source(url) or self.new_source_name(url)

    def add_source(self, url, kind=None):
        """Key of the [source] with url, created (with type kind) if needed."""
        name = self.find_source(url)
        if name:
            return name
        name = self.new_source_name(url)
        self._cfg(f"source.{name}.url", url)
        self.sources[name] = {"url": url}
        if kind:
            self._cfg(f"source.{name}.type", kind)
            self.sources[name]["type"] = kind
        return name

    def set_source(self, name, key, value):
        """Set (value None: remove) a key of a [source]."""
        if value is None:
            if key in self.sources[name]:
                self._cfg("--unset-all", f"source.{name}.{key}")
                del self.sources[name][key]
        else:
            self._cfg(f"source.{name}.{key}", value)
            self.sources[name][key] = value

    def remove_source(self, name):
        self._cfg("--remove-section", f"source.{name}")
        del self.sources[name]

    def rename_source(self, old, new):
        self._cfg("--rename-section", f"source.{old}", f"source.{new}")
        self.sources[new] = self.sources.pop(old)
        for rel, f in self.files.items():
            if f.get("source") == old:
                self.set_file(rel, "source", new)

    def source_files(self, name):
        return sorted(rel for rel, f in self.files.items() if f.get("source") == name)

    def set_filter(self, name, steps):
        """Create or replace the named filter [filter "name"]: an existing one's
        steps where they are."""
        if name in self.filters:
            self._cfg("--set-all", f"filter.{name}.step", *steps)
        else:
            for step in steps:
                self._cfg("--add", f"filter.{name}.step", step)
        self.filters[name] = list(steps)

    def remove_filter(self, name):
        self._cfg("--remove-section", f"filter.{name}")
        del self.filters[name]

    def filter_users(self, name):
        """Entries using the named filter, and named filters with a 'filter'
        step using it."""
        def uses(steps):
            return any(step_parts(s)[0] == "apply" and step_parts(s)[1][1] == name
                       for s in steps)
        return [f"{r}/" if self.kinds.get(r) == "dir" else r
                for r in sorted(self.files) if self.files[r].get("filter") == name] + \
            [f"filter {n}" for n in sorted(self.filters) if uses(self.filters[n])]

    def rename_filter(self, old, new):
        """Rename a named filter and the 'filter' steps that use it."""
        self._cfg("--rename-section", f"filter.{old}", f"filter.{new}")
        self.filters[new] = self.filters.pop(old)

        def renamed(steps):
            result = []
            for step in steps:
                kind, args = step_parts(step)
                result.append(shlex.join(["apply", args[0], new])
                              if kind == "apply" and args[1] == old else step)
            return result
        for rel, values in self.files.items():
            if values.get("filter") == old:
                self.set_file(rel, "filter", new)
        for name, steps in list(self.filters.items()):
            if renamed(steps) != steps:
                self.set_filter(name, renamed(steps))

    def remove_file(self, rel, keep_source=None):
        """Remove a [file] or [dir]; its [source] too when no other entry
        uses it (unless it is keep_source)."""
        section = self.section(rel)
        src = self.files.pop(rel, {}).get("source")
        self._cfg("--remove-section", f"{section}.{rel}")
        self.kinds.pop(rel, None)
        if src and src != keep_source and src in self.sources and \
                not any(f.get("source") == src for f in self.files.values()):
            self._cfg("--remove-section", f"source.{src}")
            del self.sources[src]

    def rename_file(self, old, new):
        section = self.section(old)
        self._cfg("--rename-section", f"{section}.{old}", f"{section}.{new}")
        self.files[new] = self.files.pop(old)
        self.kinds[new] = self.kinds.pop(old)

    def finish(self, stage=True):
        """Write the registry (removed when empty) in working tree form - line
        endings as .gitattributes / core.autocrlf say - and stage what this
        run changed in it (stage())."""
        if self.dry_run:
            return
        self.flush()
        if self.path.exists():
            if not self.sources and not self.files and not self.filters:
                self.path.unlink()
                self.items = {}
            else:
                self.repo.fix_eol(self.path)
        if stage:
            self.stage()

    def stage(self):
        """Stage what this run changed (R2): the same changes in the staged
        registry. A synced entry it hasn't comes only with its files: pulled
        or added (self.whole), or already staged as its base - then as a
        whole as the working tree has it, with its [source] and filters.
        Then every staged entry has its [source] and filters there, and one
        is removed only when no staged entry uses it. So changes made by
        hand, and what is only in the working tree (pull -W, add -W), stay
        unstaged. Comments and layout of the staged registry stay; stored as
        `git add` would store such a file; nothing of ours left: removed."""
        done, self.done = self.done, []
        whole, self.whole = {r for r in self.whole if r in self.files}, set()
        if not done and not whole:
            return
        mode, oid, items = staged_registry(self.repo)
        have, ops, dropped = dict(items), [], []

        def apply(op):
            """Add a change, and keep have as the staged registry then is."""
            nonlocal have
            ops.append(op)
            if op[0] == "--remove-section":
                have = {k: v for k, v in have.items() if k.rpartition(".")[0] != op[1]}
            elif op[0] == "--rename-section":
                have = {(op[2] + k[len(op[1]):] if k.rpartition(".")[0] == op[1] else k): v
                        for k, v in have.items()}
            elif not op[0].startswith("--"):
                have[op[0]] = [op[1]]
            elif op[0] == "--add":
                have.setdefault(op[1], []).append(op[2])
            elif op[0] == "--unset-all":
                have.pop(op[1], None)
            elif op[0] == "--set-all":
                if op[2:]:
                    have[op[1]] = list(op[2:])
                else:
                    have.pop(op[1], None)

        def copy(section):
            """A section as the working tree has it."""
            want, now = section_items(self.items, section), section_items(have, section)
            for key in list(want) + [k for k in now if k not in want]:
                values = want.get(key, [])
                if values == now.get(key):
                    continue
                if len(values) == 1 and len(now.get(key, [])) < 2:
                    apply((key, values[0]))      # a line's layout and comment stay
                else:
                    apply(("--set-all", key) + tuple(values))
        mine = set().union(*(entry_sections(self, r) for r in whole))   # copied below
        for op in done:
            if op[0] == "--rename-section":
                if section_items(have, op[1]) and not section_items(have, op[2]):
                    apply(op)
                continue
            if op[0] == "--remove-section":
                if section_items(have, op[1]) and op[1] not in mine:
                    if op[1].partition(".")[0] in ("source", "filter"):
                        dropped.append(op[1])     # unless a staged entry uses it
                    else:
                        apply(op)
                continue
            key = op[1] if op[0].startswith("--") else op[0]
            section = key.rpartition(".")[0]
            if section in mine or op[0] == "--unset-all" and key not in have:
                continue
            kind, _, rel = section.partition(".")
            if kind in BASE_KEY and not section_items(have, section) and \
                    self.files.get(rel, {}).get(BASE_KEY[kind]):
                # a synced entry the index hasn't: only with its files
                if staged_as_base(self.repo, Entry(self, rel)):
                    whole.add(rel)
                continue
            apply(op)
        for rel in sorted(whole):
            for section in sorted(entry_sections(self, rel),
                                  key=lambda x: (x.partition(".")[0] in BASE_KEY, x)):
                copy(section)
        # what the staged entries use is there; what they don't use may go
        sources = {v[0] for k, v in have.items()
                   if k.partition(".")[0] in BASE_KEY and k.rpartition(".")[2] == "source"}
        steps = dict(self.filters)
        steps.update({k.rpartition(".")[0].partition(".")[2]: v for k, v in have.items()
                      if k.startswith("filter.") and k.endswith(".step")})
        filters = set()
        for k, v in have.items():
            if k.partition(".")[0] in BASE_KEY and k.rpartition(".")[2] == "filter":
                try:
                    filters |= set(used_filters(named_steps(v[0]), steps))
                except FsError:
                    filters.add(v[0])
        for section in sorted({f"source.{n}" for n in sources} | {f"filter.{n}" for n in filters}):
            if not section_items(have, section) and section_items(self.items, section):
                copy(section)
        for section in dropped:
            kind, _, name = section.partition(".")
            if name not in (sources if kind == "source" else filters):
                apply(("--remove-section", section))
        # a [source] new here only for entries not staged (e.g. set --source of
        # one only in the working tree): not staged either
        for section in sorted({k.rpartition(".")[0] for k in have if k.startswith("source.")}):
            name = section[len("source."):]
            if name not in sources and not section_items(items, section) and \
                    self.source_files(name):
                apply(("--remove-section", section))
        write_staged(self.repo, ops, (mode, oid, items))


class Entry:
    """One [file] or [dir] entry: a file of this repository taken from a
    release asset, or the files of a directory taken from release assets
    (files of others may be there too)."""

    # some files of a directory entry (paths), see select_entries() - of this
    # object only: the entry of another layer (layer_entry()) hasn't it, so
    # those who look at them pass it on (diff, restore); status and verify
    # look at the whole entry
    only = None

    def __init__(self, reg, rel):
        self.reg, self.rel = reg, rel

    kind = property(lambda self: self.reg.section(self.rel))
    is_dir = property(lambda self: self.kind == "dir")
    # how the entry is shown: a directory with a trailing '/'
    shown = property(lambda self: self.rel + ("/" if self.is_dir else ""))
    filter = property(lambda self: self.v.get("filter") or None)   # name of its [filter]
    # its filter as steps: the named filter applied to all files
    steps = property(lambda self: named_steps(self.filter) if self.filter else [])

    @property
    def v(self):
        return self.reg.files.get(self.rel, {})

    @property
    def target(self):
        problem = path_problem(self.rel)
        if problem:
            raise FsError(f"'{self.rel}' in {REGISTRY}: {problem}")
        return self.reg.repo.top / self.rel

    @property
    def source(self):
        return self.reg.sources.get(self.name, {})

    name = property(lambda self: self.v.get("source", ""))   # key of the [source]
    url = property(lambda self: self.source.get("url", ""))
    spec = property(lambda self: entry_spec(self.v, self.source))
    asset = property(lambda self: asset_patterns(self.v))
    exclude_asset = property(lambda self: list(split_words("exclude-asset",
                                                           self.v.get("exclude-asset"))))
    sourcecode = property(lambda self: self.v.get("sourcecode", ""))   # format of the archive
    synced = property(lambda self: self.v.get("synced", ""))
    digest = property(lambda self: self.v.get("digest", ""))
    assetid = property(lambda self: self.v.get("assetid", ""))
    # the base: blob of a file, tree of a directory, as committed
    blob = property(lambda self: self.v.get(BASE_KEY[self.kind], ""))
    # a [file]'s mode, as its filter gave it (a [dir]'s are in its tree)
    mode = property(lambda self: self.v.get("mode") or None)
    filterhash = property(lambda self: self.v.get("filterhash") or None)

    def set(self, name, value):
        self.reg.set_file(self.rel, name, value)


def is_below(rel, top):
    return rel == top or rel.startswith(top + "/")


def unresolved_rel(repo, s):
    """A PATH relative to the repository's top, without resolving it (a
    pattern can't be: Windows, Python < 3.10); outside it '../..', None on
    another drive (Windows)."""
    try:
        return Path(os.path.relpath(os.path.join(repo.base, s.replace(os.sep, "/")),
                                    repo.top)).as_posix()
    except ValueError:
        return None


def names_path(repo, reg, s):
    """Does a PATH name an entry or an existing file as it is? Then it is
    no pattern, even with * ? [ (like git: 'pages/[id].tsx')."""
    return os.path.lexists(repo.base / s) or unresolved_rel(repo, s) in reg.files


def pattern_matches(repo, reg, s):
    """What a PATH with * ? [ matches - a pattern as in the shell, at the
    current directory: '*' and '?' don't match '/', '**/' any number of
    directories (glob_regex(), always anchored): (the entries, [(directory
    entry, [paths of those of its files at its base])]). A directory's base
    not in this clone: its files in the index (as for a path given as it
    is: not checked). It never looks at files on disk."""
    full = unresolved_rel(repo, s)
    if full is None:
        return [], []
    # (outside the repository: '../..', matching nothing)
    rx = glob_regex("/" + full + ("/" if s.endswith(("/", os.sep)) else ""))

    def hit(rel):
        return rx.match(rel) is not None
    # an entry by its path ('d/' only by a pattern ending in '/': 'd/*' are its files)
    entries = [e for e in reg.entries() if hit(e.rel) or e.is_dir and hit(e.shown)
               and s.endswith(("/", os.sep))]
    taken = {e.rel for e in entries}
    files = []
    for e in reg.entries():
        if e.is_dir and e.rel not in taken:
            paths = base_paths(repo, e)
            if paths is None:
                paths = {p for _, _, p in repo.index_items(e.rel)}
            mine = [p for p in sorted(paths) if hit(p)]
            if mine:
                files.append((e, mine))
    return entries, files


def select_entries(repo, reg, paths, whole=False):
    """Entries for the given paths (all entries if none given): an entry, a
    directory with entries in it, or a file (or directory) in a directory
    entry - that entry, its `only` naming which of its files; whole: for
    commands that change entries, which take whole entries only. A path
    with * ? [ is a pattern (pattern_matches()) for those it matches."""
    if not paths:
        return reg.entries()
    found = {}                # rel: entry, in the order given

    def take(entry, part=None):
        if entry.rel not in found:
            found[entry.rel] = entry
            entry.only = None if part is None else []
        e = found[entry.rel]
        if part is None:
            e.only = None
        elif e.only is not None and part not in e.only:
            e.only.append(part)
    for s in paths:
        if s in reg.files and path_problem(s):     # a broken entry, by its name
            take(Entry(reg, s))
            continue
        if is_pattern(s) and not names_path(repo, reg, s):
            entries, files = pattern_matches(repo, reg, s)
            dirs = ", ".join(f"'{shown(repo, e.shown)}'" for e, _ in files)
            if not entries and (whole or not files):
                raise FsError(f"pathspec '{s}' did not match any entry" + (
                    f" (matches files in {dirs} - give the whole entry)" if files else ""))
            if whole and files:
                raise FsError(f"pathspec '{s}' also matches files in {dirs} - give the whole "
                              "entry")
            for e in entries:
                take(e)
            for e, mine in files if not whole else []:
                for p in mine:
                    take(e, p)
            continue
        rel = repo.rel(repo.user_path(s))
        if rel in reg.files:
            take(Entry(reg, rel))
            continue
        under = [e for e in reg.entries() if rel == "." or e.rel.startswith(rel + "/")]
        if under:
            for e in under:
                take(e)
            continue
        around = next((e for e in reg.entries() if rel.startswith(e.rel + "/")), None)
        if not around:
            raise FsError(f"'{rel}' is not synced (use 'git assetsync add' to add it)")
        if whole:
            raise FsError(f"'{rel}' is in the directory entry '{shown(repo, around.shown)}' - "
                          f"give '{shown(repo, around.rel)}' (the whole entry)")
        mine = base_paths(repo, around)     # (not in this clone: not checked)
        if mine is not None and not any(is_below(p, rel) for p in mine):
            raise FsError(f"'{rel}' is not synced (in the directory entry "
                          f"'{shown(repo, around.shown)}', but not one of its files)")
        take(around, rel)
    return list(found.values())


# --------------------------------------------------------------------------
# evaluation
# --------------------------------------------------------------------------

@dataclass
class State:
    """What evaluate() finds out about an entry."""
    entry: Any
    rel: str
    error: Optional[str] = None
    warnings: list = field(default_factory=list)
    origin: Any = None
    release: Any = None       # the release the entry selects now
    assets: list = field(default_factory=list)   # its assets the entry takes
    committed: Optional[str] = None   # see evaluate()
    worktree: str = "clean"
    local: str = "clean"
    changed: bool = False     # what pull would take differs from the base:
    tag_changed: bool = False     # another release,
    digest_changed: bool = False  # other assets in the same release,
    filter_changed: bool = False  # or another filter
    pending: bool = False     # something for pull to do
    modified: bool = False    # local modifications (not allowed)
    missing: bool = False     # a file of its release gone (a directory: any), while it is
                              # an entry (not allowed) - deleted, committed or not
    gone: list = field(default_factory=list)    # those files (paths in the repository)
    total: int = 0            # and how many it got
    unchecked: bool = False   # a directory whose base isn't in this clone: not checked
    changelog: list = field(default_factory=list)   # [(path, text)] its filter read (pull)
    unknown: Optional[str] = None     # the synced release isn't in the source: what to do
    below: tuple = (None, None)   # the entry as HEAD and the index have it (None: not there)
    where: Optional[str] = None   # the layer above HEAD with a modification of its own
    staged: Optional[str] = None      # index vs HEAD: layer_change()
    unstaged: Optional[str] = None    # the working tree vs the index


def base_unavailable(st, e):
    msg = (f"synced version {st.entry.blob[:12]} not available, counts as modified ({e})")
    if msg not in st.warnings:
        st.warnings.append(msg)
    return False


def base_files(repo, entry):
    """[(mode, id, path in the repository)] of the files an entry got from
    its release - its base.
    None if the base tree of a directory isn't in this clone (committed
    together with files of others, it never is: see ensure_base)."""
    if not entry.blob:
        return []
    if not entry.is_dir:
        # no mode recorded (synced before 0.21.0, no step made files executable)
        return [(entry.mode or "100644", entry.blob, entry.rel)]
    if not repo.has_tree(entry.blob):
        return None
    return [(m, o, f"{entry.rel}/{p}") for m, k, o, p in repo.tree_entries(entry.blob)
            if k == "blob"]


def items_match_base(repo, st, items, drop=(), entry=None, quiet=False):
    """Are these files [(mode, id, path in the repository)] - of HEAD, or of
    the working tree - the base recorded in .git-assetsync (without the
    paths in drop): the same paths,
    the same modes where the base has one, and each file that differs from
    its base blob that blob stored as it would be now (.gitattributes
    changed since: LFS, line endings)? Re-storing reads the whole content
    (through the LFS filters too): only for the files that differ, all at
    once (stored_now). entry: whose base (default: st.entry). quiet: a
    base that can't be read is no match, without a warning."""
    entry = entry or st.entry
    if not entry.blob:
        return False
    try:
        base = {p: (m, o) for m, o, p in base_files(repo, entry) or [] if p not in drop}
        now = {p: (m, o) for m, o, p in items}
        if base.keys() != now.keys() or any(m != now[p][0] for p, (m, _) in base.items()):
            return False
        differ = [p for p, (_, o) in now.items() if o != base[p][1]]
        if not differ:
            return True
        # in LFS now: the pointer names the content's hash - of an asset taken
        # as it is, its digest: no download needed
        if not entry.is_dir and not entry.steps:
            ptr = repo.lfs_pointer_of(now[entry.rel][1])
            if ptr and entry.digest == f"sha256:{ptr[0]}":
                return True
        todo = [(base[p][1], p) for p in differ if (base[p][1], p) not in repo.now]
        repo.now.update(repo.stored_now(todo))
        return all(now[p][1] == repo.now[(base[p][1], p)] for p in differ)
    except FsError as e:
        return False if quiet else base_unavailable(st, e)


def base_paths(repo, entry):
    """Paths (in the repository) of the files an entry got from its release
    - those of its base; None if a directory's base tree isn't in this
    clone (see base_files())."""
    files = base_files(repo, entry)
    return None if files is None else {p for _, _, p in files}


def ensure_base(repo, reg, entry):
    """base_paths() of a directory entry; a base tree that isn't here is
    built again from the assets it was synced with, like verify does, and
    kept (keep_tree). An error if that isn't possible."""
    paths = base_paths(repo, entry)
    if paths is not None:
        return paths
    what = f"which files are those of {entry.synced} isn't known in this clone"
    if repo.dry_run:          # -n: built for this run only
        return rebuild_base(repo, reg, entry, what)
    with repo.real():         # kept: written to the repository
        return rebuild_base(repo, reg, entry, what)


def rebuild_base(repo, reg, entry, what):
    expand_steps(entry.steps, reg.filters)
    if filter_hash(entry.steps, reg.filters, repo) != entry.filterhash:
        raise FsError(f"{what}, and its filter changed since the sync")
    origin = platform_of(entry.url, entry.spec.get("type"))
    release = origin.by_tag(entry.synced)
    if not release:
        raise FsError(f"{what}, and release {entry.synced} of {origin.label} no longer exists")
    assets = entry_assets(origin, release, entry.asset, entry.sourcecode, entry.exclude_asset)
    digest, items = filter_items(repo, reg, entry, origin, release, assets)
    tree = release_tree(repo, entry.rel, items)
    if digest != (entry.digest or "").lower() or tree != entry.blob:
        raise FsError(f"{what}, and {release.tag} gives something else now")
    if repo.dry_run:
        repo.known_trees[tree] = True       # there for this run
    else:
        repo.keep_tree(tree)
    paths = base_paths(repo, entry)
    if paths is None:         # not expected: the tree is there now
        raise FsError(f"{what}, and its tree {tree} couldn't be kept")
    return paths


def release_tree(repo, rel, items, paths=None):
    """Tree of the directory rel with these items (mode, id, path in the
    repository) - with paths, only those at them."""
    return repo.make_tree([(m, o, p[len(rel) + 1:]) for m, o, p in items
                           if paths is None or p in paths])


def layer_entry(repo, entry, layer):
    """The entry as the registry of a layer below the working tree has it
    ('index', 'head'); None if it has none of that kind there."""
    reg = repo.registry(layer)
    if reg.kinds.get(entry.rel) != entry.reg.kinds.get(entry.rel):
        return None
    return Entry(reg, entry.rel)


def entry_layers(repo, entry):
    """The entry in HEAD, the index and the working tree: [(its entry there -
    None if the layer has none -, the paths of the files of its base there
    - None if (below the working tree) its base isn't in this clone, a
    directory's tree: not checked)]; None if that of the working tree
    isn't."""
    layers = []
    for layer in ("head", "index", "worktree"):
        e = entry if layer == "worktree" else layer_entry(repo, entry, layer)
        base = base_files(repo, e) if e is not None else []
        if base is None and layer == "worktree":
            return None
        layers.append((e, None if base is None else
                       {p for _, _, p in base} if entry.is_dir else {entry.rel}))
    return layers


def layer_paths(layers):
    """All paths of the entry's files in the layers (entry_layers())."""
    return set().union(*(paths or set() for _, paths in layers))


def synced_keys(entry):
    """What an entry (None: none) is synced with."""
    return entry and tuple(getattr(entry, k) for k in Committed.KEYS)


def layer_change(lower, upper, below, above):
    """What a layer has of an entry that the one below hasn't (its entries
    there - None: none -, the files at its paths there): 'A' the entry or
    its files new, 'U' another sync (base or release), else None. Files
    that differ with the same sync: one of them modified, said as such."""
    if upper is None:
        return None
    if lower is None or above and not below:
        return "A"
    if upper.blob != lower.blob or upper.mode != lower.mode or (
            upper.synced and lower.synced and upper.synced != lower.synced):
        return "U"
    return None


def at_paths(items, paths, drop=()):
    """{path: (mode, id)} of the items (mode, id, path) at these paths."""
    return {p: (m, o) for m, o, p in items if p in paths and p not in drop}


def as_items(files):
    return [(m, o, p) for p, (m, o) in files.items()]


def head_items(repo, entry, obj, paths):
    """The committed files [(mode, id, path)] of these paths of an entry -
    obj: what HEAD has at its path (head_entry)."""
    if not obj or obj[1] != ("tree" if entry.is_dir else "blob"):
        return []
    if not entry.is_dir:
        return [(obj[0], obj[2], entry.rel)]
    return [(m, o, f"{entry.rel}/{p}") for m, k, o, p in repo.tree_entries(obj[2])
            if k == "blob" and f"{entry.rel}/{p}" in paths]


def index_items(repo, head, paths):
    """What a commit would take of these paths: HEAD's files (head) where
    nothing is staged, else the staged ones."""
    staged = repo.staged()
    return [i for i in head if i[2] not in staged] + \
        [(v[0], v[1], p) for p, v in staged.items() if p in paths and v]


def layers_modified(repo, st, layers, head, drop=(), now=None):
    """Where the index or the working tree has a modification of the files
    of the entry's release - without the paths in drop: 'index',
    'worktree' or None. A layer with a synced entry must have its base
    (R1; no adaptations); one without, what the layer below has (R3).
    Only looked at where the layer differs from the one below (files or
    entry). layers: entry_layers(); head: HEAD's files at their paths;
    now: the working tree's {path: (mode, id)}, if known."""
    (eh, _), (ei, pi), (ew, pw) = layers
    index = index_items(repo, head, layer_paths(layers))
    staged = repo.staged().keys()
    if ei is not None and ei.blob:
        if pi is not None and (pi & staged or synced_keys(ei) != synced_keys(eh)) and not items_match_base(
                repo, st, as_items(at_paths(index, pi, drop)), drop=drop, entry=ei):
            return "index"
    elif pw & staged and at_paths(index, pw, drop) != at_paths(head, pw, drop):
        return "index"
    now = repo.worktree_items(pw - set(drop)) if now is None else \
        {p: v for p, v in now.items() if p in pw and p not in drop}
    if (now != at_paths(index, pw, drop) or synced_keys(ew) != synced_keys(ei)) and \
            not items_match_base(repo, st, as_items(now), drop=drop, entry=ew):
        return "worktree"
    return None


def local_state(repo, st):
    """The committed and working tree state of an entry - of the files it
    got from its release (its base); in a directory only those, other files
    there are someone else's. Each layer counts against its own entry
    (R1): HEAD's files against the base of the entry HEAD has (none there:
    nothing adapted), the index and the working tree see layers_modified().
    Without the base in this clone (a directory's): not checked
    (st.unchecked)."""
    entry = st.entry
    layers = entry_layers(repo, entry)
    if layers is None:
        st.unchecked = True
        return
    (eh, ph), (ei, _), (_, paths) = layers
    every = layer_paths(layers)
    obj = repo.head_entry(entry.rel)          # (mode, type, id)
    head = head_items(repo, entry, obj, every)    # the committed files of the release
    if obj and entry.is_dir and obj[1] != "tree":
        st.committed = "adapted"             # committed as a file
    elif head and eh is not None and eh.blob:
        if ph is not None:
            st.committed = "unmodified" if items_match_base(
                repo, st, as_items(at_paths(head, ph)), entry=eh) else "adapted"
        else:
            st.warnings.append(f"the committed files aren't checked: which are those of "
                               f"{eh.synced} isn't known in this clone")
    elif head:
        st.committed = "unmodified"
    files = [p for p in paths if (repo.top / p).is_file()]
    committed = at_paths(head, every)
    # the working tree as HEAD unless git sees a change (or a file HEAD hasn't):
    # only then its files are read
    if repo.changed_files(entry.rel) & every or every & repo.staged().keys() or \
            any(repo.work.get(p, (m, o)) not in (None, (m, o)) for m, o, p in head) or \
            any(p not in committed and (repo.top / p).is_file() for p in every):
        now = repo.worktree_items(every)
        st.worktree = "modified"          # not committed: staged or not
    else:
        now = committed
    if not files:
        st.worktree = "deleted" if head else "missing"
    elif not head:
        st.worktree = "added"
    # what differs between the layers (to be committed, not staged)
    st.below = (eh, ei)
    index = at_paths(index_items(repo, head, every), every)
    st.staged = layer_change(eh, ei, committed, index)
    st.unstaged = layer_change(ei, entry, index, now)
    gone = set(paths) - set(files)
    st.gone, st.total = sorted(gone), len(paths)
    if not files or gone:         # any file of its release: as one of a [file]
        st.local = "missing"
    elif entry.blob:
        st.where = layers_modified(repo, st, layers, head, now=now)
        st.local = "modified" if st.where or st.committed == "adapted" else "clean"


def others_modified(repo, st):
    """A directory with files of its release gone (st.gone): are the others
    modified - committed, staged or not? For pull (its release may drop the
    gone ones too) and add --force - status only says missing."""
    entry, gone = st.entry, set(st.gone)
    if not entry.is_dir or not entry.blob or len(gone) == st.total:
        return False
    layers = entry_layers(repo, entry)
    if layers is None:
        return False
    (eh, ph), _, _ = layers
    head = head_items(repo, entry, repo.head_entry(entry.rel), layer_paths(layers))
    with repo.scratch():      # only looks
        if layers_modified(repo, st, layers, head, drop=gone):
            return True
        return bool(head) and eh is not None and bool(eh.blob) and ph is not None and not items_match_base(
            repo, st, as_items(at_paths(head, ph)), drop=gone - {p for _, _, p in head}, entry=eh)


def has_release(origin, tag):
    """Has the source the release tag (from its list, if asked already)?"""
    if any(r.tag == tag for r in origin.listed or []):
        return True
    return origin.by_tag(tag) is not None


def release_changes(repo, entry, st):
    """(another release, other assets in the same one, another filter): what
    pull would take (st.release, st.assets) vs what entry was synced with."""
    now = assets_digest([(a.name, a.digest) for a in st.assets])
    if now:
        digest = bool(entry.digest and now != entry.digest.lower())
    else:             # no digests: what the platform says about the assets
        digest = bool(entry.assetid and assets_id(st.assets) != entry.assetid)
    return (st.release.tag != entry.synced, digest,
            filter_hash(entry.steps, entry.reg.filters, repo) != entry.filterhash)


class Committed:
    """An entry with what it was synced with as another one has it (that of
    HEAD; None: not synced) - for the commit message of a pull, which goes
    from what is committed (R3)."""
    KEYS = ("synced", "digest", "assetid", "blob", "filterhash", "mode")

    def __init__(self, entry, old):
        self.entry, self.old = entry, old

    def __getattr__(self, name):
        if name in self.KEYS:
            return getattr(self.old, name) if self.old is not None else \
                (None if name in ("filterhash", "mode") else "")
        return getattr(self.entry, name)


def entry_problem(repo, entry):
    """What is wrong with an entry in the registry itself (nothing asked of
    the platform); None if nothing."""
    problem = path_problem(entry.rel)
    if problem:
        return (f"{problem} - entry ignored; remove it with "
                f"'git assetsync unlink {shlex.quote(entry.rel)}'")
    if entry.reg.kinds.get(entry.rel) == "both":
        return (f"both a [file] and a [dir] entry in {REGISTRY} - remove it with "
                f"'git assetsync unlink {path_arg(repo, entry.rel)}' and add it again")
    others = entry.reg.overlapping(entry.rel, exclude=entry.rel)
    if others:
        return f"overlaps with the entry for {', '.join(others)} - entries must not overlap"
    if not entry.url:
        return f"incomplete entry in {REGISTRY} (needs a source with url)"
    try:
        if entry.filter and entry.filter not in entry.reg.filters:
            raise FsError(f"filter '{entry.filter}' not found in {REGISTRY} (define it with "
                          f"'git assetsync filter add {entry.filter} ...')")
        expand_steps(entry.steps, entry.reg.filters)
        _ = (entry.asset, entry.exclude_asset)      # their patterns readable
    except FsError as e:
        return str(e)
    return None


def evaluate(ctx, repo, entry):
    """State of an entry in three independent respects:
    upstream  - synced assets and filter vs. those of the release the source
                selects now (changed; only checked when fetching)
    committed - committed file (directory) vs. the base: the synced assets
                after the filter ('unmodified' | 'adapted' | None if not
                committed)
    worktree  - working file (directory) vs. committed version
                ('clean' | 'modified' | 'deleted' | 'added' | 'missing')
    local     - working file (directory) vs. the base ('clean' | 'modified'
                | 'missing')"""
    st = State(entry=entry, rel=entry.rel)
    st.error = entry_problem(repo, entry)
    if st.error:
        return st
    try:
        with repo.scratch():      # only looks: nothing stored in the repository
            local_state(repo, st)
    except FsError as e:
        st.error = str(e)
        return st
    # what an entry got from its release: gone - deleted, committed or not -
    # is missing, else changed is modified (both not allowed); an entry not
    # synced yet is new
    st.missing = bool(entry.blob) and st.local == "missing"
    st.modified = bool(entry.blob) and not st.missing and \
        (st.committed == "adapted" or st.local == "modified")
    if ctx.fetch:
        try:
            st.origin, st.release = ctx.release(entry.url, entry.spec)
            st.assets = entry_assets(st.origin, st.release, entry.asset, entry.sourcecode,
                                     entry.exclude_asset)
            problem = too_many_assets(entry, st.assets)
            if problem:
                raise FsError(problem)
        except FsError as e:
            st.error = str(e)
            return st
        st.tag_changed, st.digest_changed, st.filter_changed = release_changes(repo, entry, st)
        st.changed = st.tag_changed or st.digest_changed or st.filter_changed
        # the synced release isn't in the source (any source - no guessing why):
        # said, pull --all leaves it; pull PATH is the user's decision
        if st.tag_changed and entry.synced and not ctx.override:
            try:
                found = has_release(st.origin, entry.synced)
            except FsError as e:
                st.error = str(e)
                return st
            if not found:
                pull = f"'git assetsync pull {path_arg(repo, entry.shown)}' takes {st.release.tag}"
                st.unknown = (f"release {entry.synced} isn't in the local folder - if the folder "
                              f"is behind, update it (or use --remote); else {pull}"
                              if isinstance(st.origin, LocalFolder) else
                              f"release {entry.synced} is no longer on {st.origin.label} (deleted "
                              f"or renamed) - {pull}")
    st.pending = st.changed or (not entry.blob and st.worktree == "missing")
    if st.pending:
        for name in untrusted(repo, entry.steps, entry.reg.filters):
            st.warnings.append(f"filter {name} runs commands and isn't trusted here yet "
                               f"(see 'git assetsync filter trust')")
    return st


def restore_args(st):
    """The options of restore that discard an entry's modifications: none
    if only the working tree has them (from the index), else -SW (from
    HEAD; a staged pull goes too)."""
    return "" if st.where == "worktree" and st.committed != "adapted" else "-SW "


def upstream_state(st):
    """(label, note) of a pending upstream change, None if there is none."""
    e = st.entry
    if st.changed and not e.synced and e.blob:
        return "pending", f"entry changed, release {st.release.tag}"
    if st.changed and not e.synced:
        return "new", f"not synced yet, release {st.release.tag}"
    if st.tag_changed:
        return "pending", f"{e.synced} -> {st.release.tag}" + (
            ", synced release not found" if st.unknown else "")
    if st.digest_changed:
        return "pending", f"asset{'s' if len(st.assets) > 1 else ''} replaced in release {e.synced}"
    if st.filter_changed:
        return "pending", "filter changed"
    if st.worktree == "missing" and not e.blob:
        return "new", "not synced yet"
    return None


def gone_text(st):
    """How many of the files of a directory's release are missing ('' for
    a [file])."""
    return f"{len(st.gone)} of {st.total} files" if st.entry.is_dir else ""


def entry_error(entry, e):
    """The message of an error of an entry: it named once."""
    return str(e) if isinstance(e, NamedError) else f"{entry.shown}: {e}"


def report_error(st):
    """An entry that couldn't be evaluated (status, pull)."""
    error(f"{st.entry.shown}: {st.error}")


def short_code(st):
    """Three columns, like `git status -s` with upstream first: upstream (P
    pending, N new, E error), what a commit takes - the index against HEAD,
    a committed modification too - and the working tree against the index:
    A a new entry, U updated (another sync, allowed), M modified and D
    missing (both NOT ALLOWED; D in the working tree column)."""
    if st.error:
        return "E  "
    up = upstream_state(st)
    x = {"pending": "P", "new": "N"}[up[0]] if up else " "

    if st.modified and (st.where == "index" or st.committed == "adapted"):
        y = "M"
    else:
        y = st.staged or " "
    if st.missing:
        z = "D"
    elif st.modified and st.where == "worktree":
        z = "M"
    else:
        z = st.unstaged or " "
    return x + y + z


def shown(repo, rel):
    """Path relative to the current directory, like git status shows it (a
    trailing '/' of a directory kept)."""
    path = shown_path(repo, repo.top / rel)
    return path + "/" if rel.endswith("/") and path != "." else path


def path_arg(repo, rel):
    """A path as argument in a command shown to the user, who runs it in
    the current directory."""
    return cmd_arg(shown(repo, rel))


def print_short(repo, sts):
    for st in sts:
        code = short_code(st)
        if code.strip():
            line = paint(code[0], "yellow") + paint(code[1], "red" if code[1] == "M" else "green") \
                + paint(code[2], "red")
            if code[0] == "E":
                line = paint(code, "boldred")
            print(f"{line} {shown(repo, st.entry.shown)}")


def layer_row(st, lower, upper, change):
    """(label, path, note, style) of an entry that differs between two
    layers - its entry in each (None: none there)."""
    tags = [e.synced if e is not None else "" for e in (lower, upper)]
    note = " -> ".join(tags) if all(tags) and tags[0] != tags[1] else tags[1] or None
    return "updated" if change == "U" else "new file", st.entry.shown, note, "dim"


def print_long(ctx, repo, sts, verbose):
    """Sections like `git status`."""
    hints = config_bool("advice.statusHints", True)

    def section(title, hint_lines, rows, style):
        if not rows:
            return
        print(title)
        if hints:
            for h in hint_lines:
                print(f"  ({h})")
        for label, rel, note, nstyle in rows:
            line = paint(f"{label + ':':<12}{shown(repo, rel)}", style)
            print(f"\t{line}" + (f"  {paint('(' + note + ')', nstyle)}" if note else ""))
        print()

    ok = [st for st in sts if not st.error]
    if verbose:
        rows = []
        for st in ok:
            e = st.entry
            label = ("not synced" if not e.blob else "missing" if st.missing else
                     "modified" if st.modified else
                     "new" if st.worktree == "added" else "unmodified")
            rows.append((label, e.shown, origin_text(e), "dim"))
        section("Files:", [], rows, None)

    up_rows = []
    for st in ok:
        up = upstream_state(st)
        if up:
            local = ", local folder" if st.release and st.release.local else ""
            up_rows.append((up[0], st.entry.shown, up[1] + local, "dim"))
    section("Upstream changes to pull:",
            ['use "git assetsync diff --upstream <file>..." to see what pull would bring',
             'use "git assetsync pull <file>..." to update'],
            up_rows, "yellow")

    # a modification - committed or not - is never allowed: one state
    modified = [st for st in ok if st.modified]
    section("Locally modified files:",
            ['use "git assetsync diff <file>..." to see the modifications',
             'use "git assetsync restore ' + ("" if all(restore_args(st) == "" for st in modified)
                                                 else "-SW ") + '<file>..." to restore the release asset'],
            [("modified", st.entry.shown, "NOT ALLOWED", "boldred") for st in modified], "red")
    # gone while it is an entry: never allowed either
    missing = [st for st in ok if st.missing]
    section("Missing files:",
            ['use "git assetsync restore <file>..." to get them back',
             'use "git assetsync unlink <file>..." to remove their entries'],
            [("missing", st.entry.shown, ", ".join(filter(None, [
                gone_text(st), "NOT ALLOWED: still an entry"])), "boldred")
             for st in missing], "red")
    # allowed, not committed: staged, or in the working tree only (pull -W)
    fine = [st for st in ok if not st.modified and not st.missing]
    staged = [st for st in fine if st.staged]
    section("Changes to be committed:",
            ['use "git commit" to commit them',
             'use "git assetsync restore --staged <file>..." to unstage'],
            [layer_row(st, st.below[0], st.below[1], st.staged) for st in staged], "green")
    unstaged = [st for st in fine if st.unstaged]
    section("Changes not staged for commit:",
            ['use "git assetsync pull <file>..." to stage them',
             'use "git assetsync restore <file>..." to discard them'],
            [layer_row(st, st.below[1], st.entry, st.unstaged) for st in unstaged], "red")
    new = staged + unstaged

    warnings = [(st.entry.shown, w) for st in ok for w in st.warnings + [st.unknown] if w]
    if warnings:
        print("Warnings:")
        for rel, w in warnings:
            print(f"\t{paint('warning:', 'yellow')} {shown(repo, rel)}: {w}")
        print()

    folders = {}
    for st in ok:
        if isinstance(st.origin, LocalFolder):
            folders.setdefault(st.origin.label, st.origin.place)
    for label, folder in sorted(folders.items()):
        print(paint(f"releases of {label} from the local folder {folder} (git assetsync source map; "
                    "--unset: the platform)", "cyan"))
    if folders:
        print()
    if not ctx.fetch:
        print("new releases not checked (--no-fetch)")
    elif not up_rows and len(ok) == len(sts):
        what = entries_text([st.entry for st in sts])
        print("nothing to pull" + ("" if modified or missing or new else
                                   f", {'all ' if len(sts) > 1 else ''}{what} unmodified"))


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

def cmd_status(ctx, repo, args):
    """Like `git status`: exit code 0 unless --exit-code (1 = something to
    pull or a file modified) or an error (2)."""
    reg = Registry(repo)
    entries = select_entries(repo, reg, args.paths)
    prefetch_files(repo, entries)
    if not entries:
        if not args.short:
            print(f"no synced files ({REGISTRY} not found or empty)")
        return EXIT_OK
    sts = [evaluate(ctx, repo, e) for e in entries]
    for st in sts:
        if st.unchecked:
            st.warnings.append(f"which files are those of {st.entry.synced} isn't known in "
                               "this clone - local modifications not checked ('git assetsync "
                               f"verify {path_arg(repo, st.entry.shown)}' gets it)")
    attention = [st for st in sts if st.error or st.pending or st.modified or st.missing]
    rc = EXIT_ERROR if any(st.error for st in sts) else \
        EXIT_PENDING if args.exit_code and attention else EXIT_OK
    for st in sts:
        if st.error:
            report_error(st)
    if args.short:
        print_short(repo, sts)
    else:
        print_long(ctx, repo, sts, args.verbose)
    return rc


def print_mappings(maps, url=None):
    """Print mappings with their scope; entries shadowed by a later one
    (e.g. a global mapping overridden by the repository's own) are marked."""
    effective = {norm_url(m.url): i for i, m in enumerate(maps)}
    shown = 0
    for i, m in enumerate(maps):
        if url and norm_url(m.url) != norm_url(url):
            continue
        note = "" if effective[norm_url(m.url)] == i else paint("   (overridden)", "dim")
        print(f"{paint(f'[{m.scope}]', 'cyan')} {m.url} -> {mapping_text(m)}{note}")
        shown += 1
    if not shown:
        print("no mappings" + (f" for {url}" if url else ""))


def map_url(repo, arg):
    """URL for map's argument: the name of a [source] of this repository, or
    a URL (owner/repo: github.com)."""
    if repo and "://" not in arg:
        sources = Registry(repo).sources
        if arg in sources:
            if not sources[arg].get("url"):
                raise FsError(f"[source \"{arg}\"] in {REGISTRY} has no url")
            return norm_url(sources[arg]["url"])
    return norm_url(source_url(arg))


def cmd_map(args, repo):
    """Map a source URL to a local folder with releases, for local
    development and tests. Default scope is this repository's config, so
    different repositories can use different folders; --global applies to
    all repositories. Never in .git-assetsync."""
    top = repo.top if repo else None
    url = map_url(repo, args.source) if args.source else None
    if args.flat and not args.dir:
        raise FsError("--flat goes with the folder: source map --flat URL|SOURCE DIR")
    if args.pattern and not args.dir:
        raise FsError("--pattern goes with the folder: source map URL|SOURCE DIR --pattern PATTERN")
    if args.sort and not args.dir:
        raise FsError("--sort goes with the folder: source map URL|SOURCE DIR --sort name")
    if not args.dir and not args.unset:      # listing: all scopes visible here
        print_mappings(local_mappings(), url)
        return EXIT_OK
    if not url:
        raise FsError("--unset needs the source (URL or name) of the mapping to remove")
    if args.glob:
        scope = "--global"
    elif repo:
        scope = "--local"
    else:
        raise FsError("not inside a Git repository; use --global for a global mapping")
    name = scope[2:]
    matching = [m.key for m in mappings_for(url, scope)]

    def remove():
        for k in matching:
            git(["config", scope, "--unset-all", k], cwd=top)
            for var in MAP_VARS[1:]:
                git(["config", scope, "--unset-all", k[:-len("localpath")] + var], cwd=top,
                    check=False)
        config_changed()
    if args.unset:
        if not matching:
            print(f"no {name} mapping for {url}")
            return EXIT_OK
        remove()
        print(f"removed {name} mapping for {url}")
        rest = mappings_for(url)
        if rest:
            print(f"now using [{rest[-1].scope}] {mapping_text(rest[-1])}")
        return EXIT_OK
    base = repo.base if repo else Path.cwd()
    # as given, only made absolute: a link on the way stays ('..' by name)
    d = Path(os.path.abspath(base / os.path.expanduser(args.dir)))
    if not d.is_dir():
        raise FsError(f"{d} is not a directory")
    remove()
    git(["config", scope, f"assetsync.{url}.localpath", str(d)], cwd=top)
    if args.flat:
        git(["config", scope, f"assetsync.{url}.layout", "flat"], cwd=top)
    if args.pattern:
        git(["config", scope, f"assetsync.{url}.pattern", args.pattern], cwd=top)
    if args.sort == "name":
        git(["config", scope, f"assetsync.{url}.sort", "name"], cwd=top)
    config_changed()
    m = Mapping(name, "", url, d, args.flat, args.pattern, args.sort == "name")
    print(f"{paint(f'[{name}]', 'cyan')} {url} -> {mapping_text(m)}")
    folder = LocalFolder(d, url, args.flat, args.pattern)
    only = f" matching {args.pattern}" if args.pattern else ""
    if args.flat and not any(folder.matches(f.name) for f in folder.files_in(d)):
        warn(f"{d} has no files{only} yet (flat: each file is an asset of the release named like "
             "the file without its extension)")
    elif not args.flat and not any(c.is_dir() and not c.name.startswith(".")
                                   and folder.matches(c.name) for c in d.iterdir()):
        warn(f"{d} has no release folders{only} yet (one subdirectory per release, named like its "
             "tag, with the assets; or use --flat)")
    if scope == "--global" and repo:
        own = mappings_for(url, "--local")
        if own:
            warn(f"this repository has its own mapping ({own[-1].folder}), which takes precedence")
    return EXIT_OK


def registry_blobs(repo, revs):
    """Ids of the .git-assetsync of these commits, each once (commits without
    one left out) - one git call for all, as there may be many refs."""
    if not revs:
        return []
    data = "".join(f"{rev}:{REGISTRY}\n" for rev in revs).encode("utf-8")
    p = repo.git(["cat-file", "--batch-check=%(objecttype) %(objectname)"], data=data,
                 check=False)
    return list(dict.fromkeys(line.split(" ")[1] for line in out(p).splitlines()
                              if line.startswith("blob ")))


def registry_blob(repo, oid):
    """parse_registry() of a .git-assetsync blob, None if it can't be read."""
    p = repo.git(["config", "--blob", oid, "--list", "-z"], check=False)
    return parse_registry(p.stdout) if p.returncode == 0 else None


def synced_entries(parsed):
    """{(url, tag, digest): [(path, values, source)]} of the synced entries
    of a parsed registry."""
    result = {}
    for kind in BASE_KEY:
        for rel, v in sorted(parsed[kind].items()):
            src = parsed["source"].get(v.get("source", ""), {})
            if src.get("url") and v.get("synced"):
                key = (norm_url(src["url"]), v["synced"], (v.get("digest") or "").lower())
                result.setdefault(key, []).append((rel + ("/" if kind == "dir" else ""),
                                                   v, src))
    return result


def pushed_revs(repo, args):
    """(commits a push sends, commits the remote has): from the pre-push
    hook's stdin - git always passes the remote's name and URL, so without
    them the command was run by hand: HEAD. (Not isatty(): on Windows, NUL
    is a terminal.) What the remote has: the remote side of each ref and its
    remote-tracking branches."""
    if not args.hook_args:
        sent, have, refs = ["HEAD"], [], "refs/remotes/"
    else:
        sent, have, refs = [], [], f"refs/remotes/{args.hook_args[0]}/"
        for line in sys.stdin:
            parts = line.split()
            if len(parts) == 4 and parts[1].strip("0"):
                sent.append(parts[1])
                if parts[3].strip("0"):
                    have.append(parts[3])
    p = repo.git(["for-each-ref", "--format=%(objectname)", refs], check=False)
    return sent, have + out(p).splitlines()


def push_check(repo, args):
    """pre-push: entries in the pushed commits synced from a release that
    isn't on the platform, or whose assets differ from those there - e.g.
    pulled from a local folder (map). Entries the remote already has are
    not checked again. Warns on stderr; True if such an entry was found."""
    sent, have = pushed_revs(repo, args)
    have_blobs = registry_blobs(repo, have)
    found = {}
    for oid in registry_blobs(repo, sent):
        parsed = None if oid in have_blobs else registry_blob(repo, oid)
        for key, items in (synced_entries(parsed) if parsed else {}).items():
            lst = found.setdefault(key, [])
            lst += [i for i in items if i not in lst]
    # those the remote has: read only as far as needed - usually not at all,
    # the pushed commits have one of its versions of the file
    for oid in have_blobs:
        if not found:
            break
        parsed = registry_blob(repo, oid)
        for key in synced_entries(parsed) if parsed else {}:
            found.pop(key, None)
    bad = False
    for (url, tag, digest), items in sorted(found.items()):
        what = paint(", ".join(dict.fromkeys(rel for rel, _, _ in items)), "yellow", "err")
        try:
            origin = platform_of(url, items[0][2].get("type"), remote=True)
            release = origin.by_tag(tag)
            if release:
                _, v, _ = items[0]
                if v.get("sourcecode"):      # made by the server: no digest to compare
                    continue
                assets = select_assets(release, asset_patterns(v),
                                       origin.label,
                                       list(split_words("exclude-asset", v.get("exclude-asset"))))
                now = assets_digest([(a.name, a.digest) for a in assets])
                if not (now and digest and now != digest):
                    continue
        except FsError as e:
            print(f"assetsync: {what}: cannot check whether release {tag} is on the server "
                  f"({url}: {e})", file=sys.stderr)
            continue
        if release:
            print(f"assetsync: {what}: synced from assets of release {tag} that differ from "
                  f"those on the server ({url}) - publish them there first", file=sys.stderr)
        else:
            print(f"assetsync: {what}: synced from release {tag}, which is not on the server "
                  f"({url}) - publish it there first", file=sys.stderr)
        bad = True
    return bad


def index_problem(repo, entry):
    """What a commit would take wrong of an entry of the index's registry -
    its files there against its base: missing or modified; None if nothing,
    or if it can't be told offline (not synced, a directory's base not in
    this clone or not readable)."""
    problem = entry_problem(repo, entry)
    if problem:
        return problem
    base = base_files(repo, entry)
    if not base:
        return None
    paths = {p for _, _, p in base}
    head = head_items(repo, entry, repo.head_entry(entry.rel), paths)
    index = at_paths(index_items(repo, head, paths), paths)
    gone = paths - index.keys()
    if gone:
        return (f"missing{f' ({len(gone)} of {len(paths)} files)' if entry.is_dir else ''}"
                " - NOT ALLOWED while it is an entry")
    st = State(entry=entry, rel=entry.rel)
    if not items_match_base(repo, st, as_items(index)) and not st.warnings:
        return "local modifications NOT ALLOWED"
    return None           # (its base not available: can't be told, left out)


def commit_check(repo):
    """pre-commit: what a commit takes - the registry and the files in the
    index - with errors of the registry, or files of an entry's release
    modified or missing. Offline: nothing the platform must tell. Reports
    on stderr; True if something was found."""
    try:
        reg = repo.registry("index")
        entries = reg.entries()
        prefetch_files(repo, entries)
        found = [(e.shown, p) for e in entries for p in [index_problem(repo, e)] if p]
    except FsError as e:
        found = [(REGISTRY, str(e))]
    for what, problem in found:
        print(f"assetsync: {paint(what, 'yellow', 'err')}: {problem}", file=sys.stderr)
    if found:
        print("assetsync: see 'git assetsync status' and 'git assetsync diff --cached <path>'",
              file=sys.stderr)
    return bool(found)


def cmd_hook(repo, args):
    """Run by the installed hooks (HOOKS): pre-commit checks what a commit
    takes (assetsync.commitCheck), pre-push that the releases of the pushed
    commits are published (assetsync.pushCheck); each warn | error | off.
    Exit code EXIT_REFUSED only to refuse the commit or push."""
    what, doing, key = {"pre-commit": ("commit", "committing", "commitCheck"),
                        "pre-push": ("push", "pushing", "pushCheck")}[args.name]
    mode = config_get(f"assetsync.{key}").lower() or "warn"
    if mode not in ("warn", "error", "off"):
        warn(f"assetsync.{key}: unknown value '{mode}', using 'warn'")
        mode = "warn"
    if mode == "off" or not (commit_check(repo) if what == "commit" else
                             push_check(repo, args)):
        return EXIT_OK
    if mode == "error":
        print(paint(f"assetsync: {what} refused (assetsync.{key} = error)", "boldred", "err"),
              file=sys.stderr)
        return EXIT_REFUSED
    print(f"assetsync: {doing} anyway (refuse such {what}s: git config assetsync.{key} error)",
          file=sys.stderr)
    return EXIT_OK


def release_day(release):
    """'2026-10-11': the date of a release (UTC, as the platform says), ''
    if unknown."""
    return (release.date or "")[:10]


def dated(release, more=""):
    """'v1.1 (2026-10-11)', with more 'v1.1 (2026-10-11, more)': a tag in a
    commit message, with the release's date."""
    inside = ", ".join(x for x in (release_day(release), more) if x)
    return f"{release.tag} ({inside})" if inside else release.tag


def release_lines(release, assets, filter_name=None, stats=None):
    """Body lines of a commit message naming the release, assets and filter,
    and for a directory what changes in it."""
    lines = [f"Release: {release.tag} (from a local folder, not published)" if release.local
             else f"Release: {release.url or release.tag}"]
    if release.title and release.title != release.tag:
        lines.append(f"Title:   {release.title}")
    names = [a.name for a in assets]
    if len(names) == 1:
        lines.append(f"Asset:   {names[0]}")
    else:
        lines.append(f"Assets:  {', '.join(names[:5])}"
                     + (f" and {len(names) - 5} more" if len(names) > 5 else ""))
    if filter_name:
        lines.append(f"Filter:  {filter_name}")
    if stats:
        lines.append(stats_text(stats))
    return lines


def stats_text(stats):
    """What changes in a directory (tree_stats()), as in commit messages."""
    added, removed, changed, total = stats
    return f"Files:   {added} added, {removed} removed, {changed} changed ({total} in total)"


def notes_limits(repo):
    """(lines per release, lines in all) of release notes in commit
    messages: assetsync.notesLines, assetsync.notesTotalLines."""
    if repo.notes_limits is None:     # once per run
        result = []
        for key, default in (("notesLines", NOTES_LINES), ("notesTotalLines", NOTES_TOTAL_LINES)):
            v = config_get(f"assetsync.{key}")
            if v and not v.isdigit():
                raise FsError(f"assetsync.{key}: '{v}' is not a number of lines")
            result.append(int(v) if v else default)
        repo.notes_limits = tuple(result)
    return repo.notes_limits


def synced_release(st):
    """The release an entry was synced with, from the list of releases (asked
    anyway) - None if it is gone or can't be asked."""
    try:
        return next((r for r in st.origin.releases()
                     if r.tag == st.entry.synced), None) or \
            st.origin.by_tag(st.entry.synced)
    except FsError:
        return None


def releases_between(st):
    """('Since', [releases]) skipped by updating to st.release - newer than
    the synced one, older than the new one, selected by the source's rule
    (its pattern, prereleases only if it takes them) - or
    ('Reverted', [releases]) when going back to an older one: the synced one
    and those in between. Newest first; None if unknown."""
    entry, new = st.entry, st.release
    try:
        listed = st.origin.releases()
        old = synced_release(st)
        if not old or not old.order or not new.order:
            return None
        rule, pre = entry.spec.get("release"), is_true(entry.spec.get("prerelease"))
        others = [r for r in listed if r.tag not in (old.tag, new.tag) and may_take(r, rule, pre)]
    except FsError:
        return None
    if old.order < new.order:
        skipped = [r for r in others if old.order < r.order < new.order]
        return "Since", sorted(skipped, key=lambda r: r.order, reverse=True)
    reverted = [old] + [r for r in others if new.order < r.order < old.order]
    return "Reverted", sorted(reverted, key=lambda r: r.order, reverse=True)


def clean_notes(notes):
    """The lines of release notes without HTML comments (left over from
    templates), repeated blank lines and trailing blanks."""
    text = notes.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = []
    for line in text.split("\n"):
        line = line.rstrip()
        if line or (lines and lines[-1]):
            lines.append(line)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def notes_lines(notes, max_lines=NOTES_LINES, more_hint="[... see the release page for more]"):
    """Release notes shortened for a commit message: HTML comments (left
    over from templates) and repeated blank lines dropped, at most
    NOTES_LINES lines of NOTES_WIDTH characters. Indented, so that lines
    like Markdown headings ('## Changes') don't look like comments to `git
    commit`, which would strip them when the editor opens."""
    lines = [line if len(line) <= NOTES_WIDTH else line[:NOTES_WIDTH - 5] + "[...]"
             for line in clean_notes(notes)]
    more = len(lines) > max_lines
    lines = lines[:max_lines]
    while lines and not lines[-1]:
        lines.pop()
    if more:
        lines.append(more_hint)
    return [f"  {line}" if line else "" for line in lines]


def build_message(st, discarded, unchanged=False, stats=None, between=None,
                  limits=(NOTES_LINES, NOTES_TOTAL_LINES)):
    """Commit message for pull: what the file (directory) is updated to, or
    restored. unchanged: it stays the same (only its entry changes).
    between: releases_between(); limits: notes_limits()."""
    entry, release = st.entry, st.release
    rel, name, tag, old = entry.shown, entry.name, release.tag, entry.synced
    what = "directory" if entry.is_dir else "file"
    if not old and entry.blob:      # source or asset changed with set
        subject = (f"Record {rel} as {name} {dated(release, f'{what} unchanged')}"
                   if unchanged else f"Update {rel} to {name} {dated(release)}")
    elif not old:
        subject = f"Add {rel} from {name} {dated(release)}"
    elif tag != old:
        was = synced_release(st)
        day = release_day(was) if was else ""
        subject = f"Update {rel} to {name} " \
                  f"{dated(release, f'was {old}' + (f' of {day}' if day else ''))}"
    elif st.digest_changed:
        subject = f"Update {rel} from {name} " \
                  f"{dated(release, 'asset' + ('s' if len(st.assets) > 1 else '') + ' replaced')}"
    elif st.filter_changed:
        subject = f"Update {rel} from {name} {dated(release, 'filter changed')}"
    else:
        subject = f"Restore {rel} from {name} {dated(release)}"
    lines = [COMMIT_PREFIX + subject, ""] + release_lines(release, st.assets, entry.filter, stats)
    kind, others = between or ("", [])
    if others:
        tags = [dated(r) for r in others]
        lines.append(f"{kind + ':':<8} {', '.join(tags[:LIST_RELEASES])}"
                     + (f" and {len(tags) - LIST_RELEASES} more" if len(tags) > LIST_RELEASES
                        else ""))
    # notes of the new release, the texts its filter read (changelog step) -
    # also from replaced assets of the same release - then the notes of
    # those skipped; none when going back
    with_notes = [release] + others if old and tag != old and kind != "Reverted" else []
    texts = [(f"Release notes {dated(r)}:" if len(with_notes) > 1 else "Release notes:", r.notes,
              "[... see the release page for more]", r) for r in with_notes]
    log = st.changelog if with_notes or old and tag == old and st.digest_changed else []
    texts[1:1] = [(f"Changelog ({path}):", text, f"[... more in {path}]", None)
                  for path, text in log]
    per, remaining = limits
    sections = []
    for n, (heading, text, more, r) in enumerate(texts if per and remaining else []):
        if remaining <= 0:
            rest = [x for _, t, _, x in texts[n:] if x and t.strip()]
            if rest:
                sections += ["", f"[... notes of {dated(rest[0])} and older: see the release "
                                 "pages]"]
            break
        notes = notes_lines(text, min(per, remaining), more)
        if notes:
            sections += ["", heading] + notes
            remaining -= len(notes)
    lines += sections
    if discarded:
        lines += ["", "Local modifications of this repository were discarded."]
    return "\n".join(lines) + "\n"


def entry_paths(repo, items):
    """[(mode, id, path)] with LFS pointers resolved, so that diffs show the
    content (and not pointers)."""
    return [(m, repo.content_id(o, path), path) for m, o, path in items]


def diff_items(ctx, repo, reg, args):
    """(rc, [(state, base items, other items)]) of all entries that differ:
    other = the working tree or what pull would install
    (--upstream)."""
    rc, raw, upstream = EXIT_OK, [], []
    keep = ExitStack()        # with --upstream: the filtered files, stored for all at once

    def differing(entry, st, other, only):
        # files the same on both sides aren't shown: not read (LFS) at all;
        # only: those of the files given (see select_entries)
        base = base_files(repo, entry) or []
        if only is not None:
            base, other = ([i for i in items if any(is_below(i[2], o) for o in only)]
                           for items in (base, other))
        same = set(base) & set(other)
        if set(base) != same or set(other) != same:
            raw.append((entry, st, [i for i in base if i not in same],
                        [i for i in other if i not in same]))
    entries = select_entries(repo, reg, args.paths)
    prefetch_files(repo, entries)
    for entry in entries:
        st = evaluate(ctx, repo, entry)
        if st.unchecked and not st.error:       # a directory: get its base first
            try:
                ensure_base(repo, reg, entry)
                st = evaluate(ctx, repo, entry)
            except FsError as e:
                st.error = str(e)
        if st.error:
            report_error(st)
            rc = EXIT_ERROR
            continue
        if not (st.changed if args.upstream else args.cached or st.local != "clean"):
            continue
        try:
            if args.cached:       # the index, against the base of its entry
                src = layer_entry(repo, entry, "index")
                if src is None or not src.blob:       # not staged: nothing to show
                    continue
                if src.is_dir:
                    ensure_base(repo, src.reg, src)
                paths = base_paths(repo, src) or set()
                differing(src, dc_replace(st, entry=src),      # named as staged
                          [i for i in repo.index_items(entry.rel) if i[2] in paths], entry.only)
                continue
            if args.upstream:
                for w in st.warnings:
                    warn(f"{entry.shown}: {w}")
                _, files = filtered_files(repo, reg, entry, st.origin, st.release, st.assets,
                                          keep)
                upstream.append((entry, st, files))
                continue
            # its files (in a directory, not others'), as git add would store them
            differing(entry, st, [(m, o, p) for p, (m, o)
                                  in repo.worktree_items(base_paths(repo, entry) or set()).items()],
                      entry.only)
        except FsError as e:
            error(entry_error(entry, e))
            rc = EXIT_ERROR
    with keep:
        for (entry, st, _), other in zip(upstream, stored_items(repo, [f for _, _, f in upstream])):
            differing(entry, st, other, entry.only)
    repo.lfs_pointers(o for _, _, b, other in raw for _, o, _ in b + other)   # all at once
    groups = []
    for entry, st, base, other in raw:
        try:
            groups.append((st, entry_paths(repo, base), entry_paths(repo, other)))
        except FsError as e:
            error(f"{entry.shown}: {e}")
            rc = EXIT_ERROR
    return rc, groups


def diff_groups(ctx, repo, args):
    """Checks the options of diff / difftool and evaluates the entries."""
    if args.release and not args.upstream:
        raise FsError("--release requires --upstream")
    if args.cached and args.upstream:
        raise FsError("--cached cannot be combined with --upstream")
    ctx.fetch, ctx.override = args.upstream, args.release
    return diff_items(ctx, repo, Registry(repo), args)


def cmd_diff(ctx, repo, args):
    """One `git diff <tree> <tree>` over all entries that differ: real paths,
    the repository's diff settings and pager, options after `--`."""
    rc, groups = diff_groups(ctx, repo, args)
    left = [i for _, items, _ in groups for i in items]
    right = [i for _, _, items in groups for i in items]
    if not left and not right:
        return rc
    color = {"always": ["--color=always"], "never": ["--no-color"]}.get(args.color, [])
    prefixes = ["--src-prefix=synced/", "--dst-prefix=" + (
        "upstream/" if args.upstream else "staged/" if args.cached else "local/")]
    # --exit-code, --quiet: given to git diff, also before '--' (as for status)
    own = [o for o, given in (("--exit-code", args.exit_code), ("--quiet", args.quiet)) if given]
    p = subprocess.run(["git", "diff"] + color + prefixes + own + args.extra
                       + [repo.make_tree(left), repo.make_tree(right)], cwd=repo.top)
    if p.returncode > 1:
        rc = EXIT_ERROR
    elif p.returncode == 1 and {"--exit-code", "--quiet"} & set(own + args.extra):
        rc = max(rc, EXIT_PENDING)      # like `git diff --exit-code`: 1 = differences
    return rc


def difftool_prompting(args):
    """Ask before each file like `git difftool` (also with paths given):
    -y/--no-prompt or --prompt, the last one given, else difftool.prompt
    (default: ask)."""
    return config_bool("difftool.prompt", True) if args.prompt is None else args.prompt


def difftool_name(extra):
    for i, a in enumerate(extra):              # -t TOOL / --tool=TOOL passed after --
        if a.startswith("--tool="):
            return a.split("=", 1)[1]
        if a in ("-t", "--tool") and i + 1 < len(extra):
            return extra[i + 1]
    for key in ("diff.tool", "merge.tool"):
        name = config_get(key)
        if name:
            return name
    return "difftool"


def safe_name(text):
    return re.sub(r"[^A-Za-z0-9._-]", "_", text)


def cmd_difftool(ctx, repo, args):
    """diff in the configured difftool: file by file (temp copies named
    synced-<tag>, upstream-<tag>; without --upstream the real working
    file, so edits made in the tool are kept),
    or with -d both sides as directories (`git difftool -d` of two trees)."""
    rc, groups = diff_groups(ctx, repo, args)
    if not groups:
        return rc
    if args.dir_diff:
        left = repo.make_tree([i for _, items, _ in groups for i in items])
        right = repo.make_tree([i for _, _, items in groups for i in items])
        # links to working tree files fail on Windows without the privilege
        # for symbolic links: copies there (--symlinks after -- overrides)
        copies = ["--no-symlinks"] if os.name == "nt" else []
        subprocess.run(["git", "difftool", "-d"] + copies + args.extra + [left, right],
                       cwd=repo.top)
        return rc
    pairs = []          # (state, path, base id or None, other id or None)
    for st, base, other in groups:
        old = {path: (m, o) for m, o, path in base}
        new = {path: (m, o) for m, o, path in other}
        for path in sorted(set(old) | set(new)):
            if old.get(path) != new.get(path):
                pairs.append((st, path, (old.get(path) or (None, None))[1],
                              (new.get(path) or (None, None))[1]))
    prompt = difftool_prompting(args)
    tool = difftool_name(args.extra)
    with tempfile.TemporaryDirectory(prefix="assetsync-") as td:
        for n, (st, path, base, other) in enumerate(pairs, 1):
            if prompt:
                print(f"\nViewing ({n}/{len(pairs)}): '{shown(repo, path)}'")
                print(f"Launch '{tool}' [Y/n/q]? ", end="", flush=True)
                answer = sys.stdin.readline()
                if not answer or answer.strip().lower().startswith("q"):   # EOF or quit
                    print()
                    break
                if answer.strip().lower().startswith("n"):
                    continue

            def tmpfile(label, oid):
                """The blob in working tree form (empty if none), named like
                the file, in a directory named label."""
                f = Path(td) / str(n) / safe_name(label) / Path(path).name    # keep the extension
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(repo.checkout_form(oid, path) if oid else b"")
                return str(f)
            synced = st.entry.synced or "none"
            left = tmpfile(f"synced-{synced}", base)
            if args.upstream:
                right = tmpfile(f"upstream-{st.release.tag}", other)
            elif args.cached:
                right = tmpfile("staged", other)
            elif other:
                right = str(repo.top / path)
            else:
                right = tmpfile("deleted", None)
            subprocess.run(["git", "difftool", "--no-index", "-y"] + args.extra + [left, right],
                           cwd=repo.top)
    return rc


def propose_message(repo, msg):
    """Add a proposed commit message to .git/SQUASH_MSG, which a plain `git
    commit` (and IDEs) offer; git removes it after the next commit.
    Proposals are collected - of several commands, also with one of git's
    own (merge --squash); the same one again changes nothing. A copy of it
    all goes to .git/ASSETSYNC_MSG (always that file, overwritten): it
    brings the message back when SQUASH_MSG is gone. Returns the copy."""
    squash, copy = repo.gitdir / "SQUASH_MSG", repo.gitdir / "ASSETSYNC_MSG"
    if squash.exists():
        prev = squash.read_text(encoding="utf-8", errors="replace")
        msg = prev if msg in prev else prev.rstrip("\n") + "\n\n" + msg
    for f in (squash, copy):
        f.write_bytes(msg.encode("utf-8"))
    return copy


def shown_path(repo, path):
    """A path as shown to the user: relative to the current directory if
    possible (not across drives on Windows), else absolute."""
    try:
        return Path(os.path.relpath(path, repo.base)).as_posix()
    except ValueError:            # Windows: another drive
        return Path(path).as_posix()


def report_staged(repo, name, msg, done):
    """Propose the commit message and tell how to commit what a command
    staged without committing: a plain `git commit`."""
    copy = shown_path(repo, propose_message(repo, msg))
    print(f"{name}: {done}. Commit with:\n    git commit\n(it offers the proposed commit "
          f"message; a copy stays in {copy})")


def save_discarded(repo, worktree, index=(), known=None):
    """Before files are replaced or deleted - in the working tree (paths
    worktree) and in the index (paths index): content that would be lost
    (find_discarded) is kept as an object, and how to get it back is
    printed (restore, rm -f, --overwrite)."""
    keep_discarded(repo, find_discarded(repo, worktree, index, known))


def find_discarded(repo, worktree, index=(), known=None, synced=None):
    """Content that replacing or deleting these files - in the working tree
    (paths worktree) and in the index (paths index) - would lose: not
    committed, not staged where the index stays, not in the working tree
    where that stays, not what a release gave (synced: {path: {blobs}} of
    the entries' bases, in each layer - pull gets it again). known: {path: blob} of working
    tree files already hashed. Returns [(path, how, blob)]: blob None for a
    working tree file (not stored yet), a staged version's ", as staged"."""
    worktree, index = set(worktree), set(index)
    paths = sorted(worktree | index)
    if not paths:
        return []
    files = [p for p in paths if (repo.top / p).is_file() and not (repo.top / p).is_symlink()]
    known = dict(known or {})
    rest = [p for p in files if p not in known]
    if rest:
        known.update(zip(rest, repo.git(["hash-object", "--stdin-paths"],
                                        data="\n".join(rest).encode("utf-8")).stdout.decode().split()))
    staged, head = {}, {}     # {path: blob}
    for part in chunks(paths):
        for found, at, args in ((staged, 1, ["ls-files", "-s", "-z", "--"] + [lit(p) for p in part]),
                                (head, 2, ["ls-tree", "-z", "HEAD", "--"]
                                 + [tree_path(p) for p in part])):
            p = repo.git(args, check=False)
            found.update((path, info[at]) for info, path in ls_items(p.stdout))
    synced = synced or {}
    lost = [p for p in files if p in worktree and known[p] != head.get(p)
            and known[p] not in synced.get(p, ())
            and not (p not in index and known[p] == staged.get(p))]
    # a staged version that is in the working tree stays there or is kept with it
    gone = [p for p in index if staged.get(p)
            and staged[p] not in (head.get(p), known.get(p)) and staged[p] not in synced.get(p, ())]
    return [(p, "", None) for p in lost] + [(p, ", as staged", staged[p]) for p in gone]


def keep_discarded(repo, found):
    """Keep what find_discarded() found (working tree files as they are, no
    filters: `git show` gives them back exactly), and say so."""
    lost = [p for p, _, oid in found if oid is None]
    ids = dict(zip(lost, repo.git(["hash-object", "-w", "--no-filters", "--stdin-paths"],
                                  data="\n".join(lost).encode("utf-8")).stdout.decode().split())) \
        if lost else {}
    named = sorted((p, how, oid or ids[p]) for p, how, oid in found)
    for path, how, oid in named:
        print(f"{paint('discarded:', 'yellow')} {path}{how} (git show {oid[:12]} to get it back)")


def git_mode(executable):
    """The mode git stores a file with."""
    return "100755" if executable else "100644"


def exec_bit(st):
    """Is a file (its os.stat()) executable as git add takes it - the
    owner's bit; never on Windows."""
    return os.name != "nt" and bool(st.st_mode & 0o100)


def set_executable(path, executable):
    mode = path.stat().st_mode
    os.chmod(path, mode | 0o111 if executable else mode & ~0o111)


def remove_empty_dirs(target, paths):
    """Remove the directories of these files (below target) that are empty
    now; others' empty directories elsewhere stay."""
    dirs = {Path(p).parent for p in paths}
    for d in sorted(dirs, key=lambda x: len(x.parts), reverse=True):
        while d != target and target in d.parents:
            try:
                d.rmdir()               # only an empty one
            except OSError:
                break
            d = d.parent


def in_the_way(repo, rel, new, base, there):
    """Paths of others at or below rel that new files (paths in the
    repository) not in base would replace: the same path (also in another
    case), a file where a directory is needed, a directory where the file
    goes. there: the files git sees there (dir_files()). Sorted."""
    seen = {p.lower(): p for p in there if p not in base and (p == rel or p.startswith(rel + "/"))}
    own = {p.lower() for p in base}     # renamed in case only: its own file, deleted first
    found = set()
    for path in sorted(set(new) - set(base)):
        full = repo.top / path
        if path.lower() in seen:              # named as it is (also on case-insensitive disks)
            found.add(seen[path.lower()])
        elif path.lower() not in own and (full.exists() or full.is_symlink()):
            found.add(path)
        parts = path.split("/")
        for i in range(len(rel.split("/")) + 1, len(parts)):
            up = "/".join(parts[:i])
            if (repo.top / up).is_file() or (repo.top / up).is_symlink():
                found.add(up)
    return sorted(found)


def install_entries(repo, jobs, modified=None, worktree_only=False, synced=None):
    """Install what entries get, all at once - jobs [(entry, its files {path
    in the repository: (file, executable)}, base: the paths of the files it
    has from its release now, overwrite)]: of the files it had, those the
    release no longer gives are deleted, the others replaced. Files of
    others in the way of a new one (also where a directory is needed) only
    go with overwrite - unless one is what the release gives: then it is
    the entry's. Stored as git add would (one add_files()), staged (one
    update-index) and written as git checkout writes them (one
    checkout-index): also files the repository ignores (e.g. *.lib) - the
    entry has them. Returns {entry path: its blob (a [file]) or tree, or
    the FsError for it}; files of others there are left alone. With -n
    (repo.dry_run): checked and computed, nothing changed.
    modified: {entry path: do committed modifications go} of the entries
    whose local modifications go (pull --overwrite) - those that lose
    something (else the working tree has what the release gives already)
    are warned about. worktree_only (pull -W): the index stays as it is.
    synced: {path: {blobs}} of the entries' bases - not lost (find_discarded).
    Returns (that, the paths of the entries that lose something)."""
    result, ready = {}, []
    seen = repo.dir_files(*[entry.rel for entry, _, _, _ in jobs]) if jobs else []
    for entry, files, base, overwrite in jobs:
        dirs = [p for p in files if (repo.top / p).is_dir()]
        # a file where a directory above the entry is needed: not the entry's to replace
        above = next((str(d.as_posix()) for d in reversed(Path(entry.rel).parents)
                      if str(d) != "." and ((repo.top / d).is_file() or (repo.top / d).is_symlink())),
                     None)
        if above:
            result[entry.rel] = FsError(f"'{above}' is a file where the directory of "
                                        f"{entry.shown} is needed - move it away")
        elif entry.is_dir and entry.target.exists() and not entry.target.is_dir():
            result[entry.rel] = FsError(f"'{entry.rel}' is a file")
        elif dirs:
            result[entry.rel] = FsError(f"'{dirs[0]}' is a directory in the working tree")
        else:
            ready.append((entry, files, set(base), overwrite,
                          in_the_way(repo, entry.rel, files, base, seen)))
    ids = repo.add_files({p: src for _, files, _, _, _ in ready for p, (src, _) in files.items()})
    # what is there now where new files go (in the way, or the entry's own)
    there = repo.worktree_items([p for _, files, base, _, others in ready
                                 for p in files if p in base or p in others])
    jobs, worktree, index, gone_all, theirs_all = [], [], [], [], []
    theirs_of = {}            # {entry path: files of others in its way}
    for entry, files, base, overwrite, others in ready:
        # a file in the way that is what the release gives - also its mode: the
        # entry's now
        others = [o for o in others if not (o in files and there.get(o) ==
                                            (git_mode(files[o][1]), ids[o]))]
        if len(others) == 1 and not overwrite:
            result[entry.rel] = FsError(f"'{others[0]}' is in the way of the release - use "
                                        "--overwrite to replace it")
            continue
        if others and not overwrite:
            shown = ", ".join(others[:3]) + (f" and {len(others) - 3} more" if len(others) > 3 else "")
            result[entry.rel] = FsError(f"'{entry.shown}': files of others in the way of the "
                                        f"release: {shown} - use --overwrite to replace them")
            continue
        gone = sorted(base - set(files))
        theirs = [p for o in others for p in ([o] if (repo.top / o).is_file() else repo.dir_files(o))]
        worktree += theirs + gone + [p for p in files if p in there and there[p][1] != ids[p]]
        index += theirs + gone + list(files)
        gone_all += gone
        theirs_all += others
        theirs_of[entry.rel] = set(theirs)
        jobs.append((entry, files))
    items = sorted((git_mode(v[1]), ids[p], p)
                   for _, files in jobs for p, v in files.items())
    found = find_discarded(repo, worktree, [] if worktree_only else index,
                           {p: o for p, (_, o) in there.items()}, synced)
    lost = {p for p, _, _ in found}
    modified = modified or {}
    # of its own files, not those of others in its way
    discarding = {entry.rel for entry, _ in jobs if entry.rel in modified and (
        modified[entry.rel] or any(p not in theirs_of[entry.rel] and (
            p == entry.rel or p.startswith(entry.rel + "/")) for p in lost))}
    if repo.dry_run:
        for entry, files in jobs:
            result[entry.rel] = release_tree(repo, entry.rel, items, files) if entry.is_dir \
                else ids[entry.rel]
        return result, discarding
    for entry, _ in jobs:
        if entry.rel in discarding:
            warn(f"{entry.shown}: discarding local modifications")
    keep_discarded(repo, found)
    for path in theirs_all:
        full = repo.top / path
        if full.is_dir() and not full.is_symlink():
            shutil.rmtree(full)
        else:
            full.unlink()
    if theirs_all and not worktree_only:
        repo.git(["rm", "-r", "-q", "--cached", "--ignore-unmatch", "--pathspec-from-file=-",
                  "--pathspec-file-nul"], data="\0".join(lit(p) for p in theirs_all).encode("utf-8"))
    for path in gone_all:
        if (repo.top / path).is_file():
            (repo.top / path).unlink()
    for entry, _ in jobs:
        if entry.is_dir:
            remove_empty_dirs(entry.target, [repo.top / p for p in gone_all
                                             if p.startswith(entry.rel + "/")])
    if gone_all and not worktree_only:
        repo.git(["update-index", "-z", "--force-remove", "--stdin"],
                 data="\0".join(gone_all).encode("utf-8"))
    for _, _, p in items:
        (repo.top / p).parent.mkdir(parents=True, exist_ok=True)
        repo.forget(p)                      # changes now
    if items:                 # -W: written through a temporary index
        with repo.temp_index() if worktree_only else nullcontext() as env:
            repo.git(["update-index", "-z", "--add", "--index-info"], env=env,
                     data="".join(f"{m} {o}\t{p}\0" for m, o, p in items).encode("utf-8"))
            repo.git(["checkout-index", "-f", "-z", "--stdin"], env=env,
                     data="\0".join(p for _, _, p in items).encode("utf-8"))
    for entry, files in jobs:
        if entry.is_dir:
            tree = release_tree(repo, entry.rel, items, files)
            repo.keep_tree(tree)          # also with -W: its entry has it
            result[entry.rel] = tree
        else:
            result[entry.rel] = ids[entry.rel]
    return result, discarding


def tree_stats(repo, old, new):
    """(added, removed, changed, total) files from tree old (None: none) to new."""
    after = {p: (m, o) for m, _, o, p in repo.tree_entries(new)}
    if not old:
        return len(after), 0, 0, len(after)
    before = {p: (m, o) for m, _, o, p in repo.tree_entries(old)}
    return len(after.keys() - before), len(before.keys() - after), \
        sum(1 for p in after.keys() & before if after[p] != before[p]), len(after)


def one_file(files, entry):
    """The files of a [file] entry: exactly one."""
    if len(files) != 1:
        raise NamedError(f"{entry.shown}: the filter gives {len(files)} files, a file needs exactly "
                      f"one - narrow the filter, or add '{entry.rel}/' as a directory")
    return files


def too_many_assets(entry, assets):
    """What is wrong if a [file] without a filter has more than one asset
    (they are its files as they are, it needs exactly one) - known before
    downloading; else None."""
    if entry.is_dir or entry.steps or len(assets) < 2:
        return None
    only = "; only the source code archive: --no-asset" \
        if any(isinstance(a, SourceArchive) for a in assets) else ""
    return (f"{len(assets)} assets ({', '.join(a.name for a in assets)}), a file needs exactly "
            f"one - narrow them with --asset / --exclude-asset (add, set{only}), or give a filter")


def pull_done(repo, reg, job, base):
    """The rest of pulling an entry, once its files are installed (base: its
    new blob or tree): its keys, its part of the commit message. Returns
    (that part, the paths to commit, tree_stats() of a directory)."""
    entry, st = job.entry, job.st
    stats = tree_stats(repo, job.old, base) if entry.is_dir else None
    # noted: committed modifications that go - uncommitted ones never were in the history
    msg = build_message(job.view, job.discard and st.committed == "adapted",
                        unchanged=base == job.view.entry.blob, stats=stats,
                        between=job.between, limits=job.limits)
    entry.set("synced", st.release.tag)
    entry.set("digest", job.digest)
    entry.set("assetid", assets_id(st.assets))
    entry.set("filterhash", filter_hash(entry.steps, reg.filters, repo))
    entry.set(BASE_KEY[entry.kind], base)
    if not entry.is_dir:
        entry.set("mode", git_mode(job.files[entry.rel][1]))
    reg.whole.add(entry.rel)          # staged with its files
    return msg, set(job.base) | set(job.files), stats


def staged_as_base(repo, entry):
    """Has the index the files of the entry's base, as they are (e.g. moved
    with git mv)? Then staging the entry keeps it consistent."""
    base = base_files(repo, entry)
    if not base:
        return False
    index = at_paths(repo.index_items(entry.rel), {p for _, _, p in base})
    return index.keys() == {p for _, _, p in base} and all(
        index[p][1] == o and m in (None, index[p][0]) for m, o, p in base)


def staged_as_is(repo, entry):
    """Has the index the entry as the working tree has it (what it was synced
    with)? Then, both unmodified, also its files."""
    ei = layer_entry(repo, entry, "index")
    return ei is not None and synced_keys(ei) == synced_keys(entry)


def layer_bases(repo, entries):
    """{path: {blobs}} of the bases of these entries in each layer - what
    pull can get again, not lost when replaced (find_discarded)."""
    bases = {}
    for entry in entries:
        for e, _ in entry_layers(repo, entry) or [(entry, None)]:
            for _, o, p in (base_files(repo, e) or []) if e is not None else []:
                bases.setdefault(p, set()).add(o)
    return bases


def pull_one(ctx, repo, reg, st, args, keep):
    """Prepare updating one entry: fetched and filtered (the files kept until
    installed with the others: keep, an ExitStack). Returns the job for
    install_entries() and pull_done() - None if there is nothing to do."""
    entry, rel = st.entry, st.entry.shown
    # a directory: which files are those of its release (its base) - to be
    # replaced or deleted - and are they unmodified? Built again if not here
    base = ()
    as_staged = args.worktree or staged_as_is(repo, entry)
    if entry.is_dir and entry.blob and (st.pending or args.overwrite or not as_staged):
        try:
            base = ensure_base(repo, reg, entry)
        except FsError as e:
            if not args.overwrite:
                raise FsError(f"{rel}: {e} - with --overwrite the files of {st.release.tag} "
                              "are added, none deleted")
            warn(f"{rel}: {e} - adding the files of {st.release.tag}, deleting none")
        else:
            if st.unchecked:
                st = evaluate(ctx, repo, entry)
                if st.error:
                    raise FsError(f"{rel}: {st.error}")
    elif not entry.is_dir and entry.blob:
        base = {entry.rel}    # its file: what its release gave
    ei = layer_entry(repo, entry, "index")
    if entry.is_dir and not args.worktree and ei is not None and ei.blob and ei.blob != entry.blob:
        try:                  # those the index has go too
            base = set(base) | ensure_base(repo, ei.reg, ei)
        except FsError as e:
            if not args.overwrite:
                raise FsError(f"{rel}: {e} (as staged) - with --overwrite the files of "
                              f"{st.release.tag} are added, none deleted")
            warn(f"{rel}: {e} (as staged) - deleting none of its files")
    # missing: only restore gets it back - unless the release pull takes
    # dropped those files too (no conflict, as the same change in a git merge)
    fetched = None
    if st.missing and entry.is_dir and st.pending:
        fetched = filtered_files(repo, reg, entry, st.origin, st.release, st.assets, keep, st)
    if st.missing and (fetched is None or set(st.gone) & fetched[1].keys()):
        raise MissingError(f"{rel}: missing{f' ({gone_text(st)})' if entry.is_dir else ''} - "
                           f"NOT ALLOWED while it is an entry; get it back with 'git assetsync "
                           f"restore {path_arg(repo, rel)}', or remove the entry with 'git "
                           f"assetsync unlink {path_arg(repo, rel)}'")
    modified = st.modified or (st.missing and others_modified(repo, st))
    # the index too has what pull gives (with -W: only the working tree counts)
    if not st.pending and not modified and as_staged:
        print(f"{rel}: {paint('up to date', 'green')}")
        return None
    # like `git pull` with no merge possible: local modifications are never
    # overwritten silently
    if modified and not args.overwrite:
        raise FsError(f"{rel}: local modifications NOT ALLOWED - it must stay what its release "
                      f"gives; discard them with 'git assetsync restore {restore_args(st)}"
                      f"{path_arg(repo, rel)}', or update anyway with 'git assetsync pull "
                      f"--overwrite {path_arg(repo, rel)}'")
    for w in st.warnings:
        warn(f"{rel}: {w}")
    # before anything changes: the releases in between, the limits of the
    # notes, the tree it had (for the statistics)
    digest, files = fetched or filtered_files(repo, reg, entry, st.origin, st.release,
                                              st.assets, keep, st)
    # the commit message goes from what is committed (R3) - unless the entry
    # changed since its sync (set: another source, other assets)
    eh = layer_entry(repo, entry, "head") if entry.synced else entry
    view = dc_replace(st, entry=Committed(entry, eh if eh is not None and eh.blob else None))
    view.tag_changed, view.digest_changed, view.filter_changed = release_changes(repo, view.entry,
                                                                               view)
    was = view.entry.blob
    return SimpleNamespace(
        entry=entry, st=st, view=view, discard=modified, digest=digest, files=files, base=base,
        overwrite=args.overwrite, limits=notes_limits(repo),
        between=releases_between(view) if view.entry.synced and view.tag_changed else None,
        old=was if entry.is_dir and was and repo.has_tree(was) else None)


def entries_text(entries):
    """'2 files', '1 file and 1 directory', ..."""
    dirs = sum(1 for e in entries if e.is_dir)
    files = len(entries) - dirs
    return and_list(([plural(files, "file")] if files else [])
                    + ([plural(dirs, "directory").replace("directorys", "directories")]
                       if dirs else []))


def pull_message(entries, msgs):
    """The commit message of a pull: that of the one entry, or for several a
    subject naming them, then the message of each (without the prefix)."""
    if len(msgs) == 1:
        return msgs[0]
    names = sorted({e.name for e in entries})
    subject = (f"{COMMIT_PREFIX}Update {entries_text(entries)} from "
               + (names[0] if len(names) == 1 else plural(len(names), "source")))
    return "\n\n".join([subject] + [m[len(COMMIT_PREFIX):].rstrip("\n") for m in msgs]) + "\n"


def pull_note(st):
    """What a pull of an entry brings to the working tree, as status notes
    it: v1.0 -> v1.1, asset replaced, filter changed; otherwise (not synced
    yet, --overwrite, after pull -W) its release."""
    old, new = st.entry.synced, st.release.tag
    if old and old != new:
        return f"{old} -> {new}"
    up = upstream_state(st) if old else None
    return up[1] if up else new


def one_off_hint(ctx, st):
    """After pull --release: the source still selects another release, which
    status shows as pending and a plain pull goes back to."""
    try:
        _, selected = ctx.release(st.entry.url, st.entry.spec, override=False)
    except FsError:
        return
    if selected.tag != st.release.tag:
        rel = path_arg(st.entry.reg.repo, st.entry.shown)
        print(f"note: {st.entry.shown}: it still selects {selected.tag} - 'git "
              f"assetsync pull {rel}' goes back to it; to stay on {st.release.tag}: 'git "
              f"assetsync set {rel} --release {shlex.quote(st.release.tag)}'")


def cmd_pull(ctx, repo, args):
    reg = Registry(repo)
    reg.dry_run = args.dry_run
    if args.all and args.paths:
        raise FsError("--all cannot be combined with paths")
    if args.all:
        entries = reg.entries()
    elif args.paths:
        entries = select_entries(repo, reg, args.paths, whole=True)
    else:
        raise FsError("specify file(s) or --all")
    prefetch_files(repo, entries)     # each pull changes only its own files
    ctx.override = args.release
    rc, done, worktree_only = EXIT_OK, 0, False
    pulled, notes, msgs, paths, jobs, hints = [], [], [], set(), [], []
    keep = ExitStack()        # the fetched files, until installed
    for entry in entries:
        st = evaluate(ctx, repo, entry)
        if st.error:
            report_error(st)
            rc = EXIT_ERROR
            continue
        if args.all and st.missing and not (entry.is_dir and st.pending):
            warn(f"{entry.shown}: missing - left out (see 'git assetsync status')")
            done += 1
            continue
        if args.all and st.unknown:
            warn(f"{entry.shown}: synced release {entry.synced} not found - left out (see "
                 "'git assetsync status')")
            done += 1
            continue
        if args.all and not st.pending and not (args.overwrite and st.modified) and \
                (args.worktree or staged_as_is(repo, entry)):
            continue
        done += 1
        if args.verbose:
            print(f"{entry.shown}: {paint(origin_text(entry), 'dim')}", flush=True)
        try:
            job = pull_one(ctx, repo, reg, st, args, keep)
            if args.release and (st.pending or st.modified):
                hints.append(st)
        except MissingError as e:
            if not args.all:
                error(str(e))
                rc = EXIT_ERROR
            else:             # its release still has a file gone: as above
                warn(f"{entry.shown}: missing - left out (see 'git assetsync status')")
            continue
        except FsError as e:   # report and carry on with the other files
            error(str(e))
            rc = EXIT_ERROR
            continue
        if job:
            jobs.append(job)
    with keep:                # all at once
        # committed modifications go - not with -W: HEAD and the index stay
        modified = {j.entry.rel: j.st.committed == "adapted" and not args.worktree
                    for j in jobs if j.discard}
        installed, discarding = install_entries(
            repo, [(j.entry, j.files, j.base, j.overwrite) for j in jobs], modified,
            worktree_only=args.worktree, synced=layer_bases(repo, [j.entry for j in jobs])) \
            if jobs else ({}, set())
        for job in jobs:      # only if something is lost
            job.discard = job.entry.rel in discarding
    for job in jobs:
        if isinstance(installed[job.entry.rel], FsError):
            error(str(installed[job.entry.rel]))
            rc = EXIT_ERROR
            continue
        # from the working tree, before pull_done changes it (the message: from HEAD)
        note = pull_note(job.st)
        msg, done_paths, stats = pull_done(repo, reg, job, installed[job.entry.rel])
        if args.worktree and not args.dry_run:     # its entry too: in the working tree only
            print(f"{job.entry.shown}: {paint('updated in the working tree only', 'green')}"
                  f" ({note})")
            worktree_only = True
            continue
        if args.dry_run:      # what pull would do: its commit message's subject and files
            print(f"would: {msg.splitlines()[0][len(COMMIT_PREFIX):]}"
                  + (" - discarding local modifications" if job.discard else ""))
            if stats:
                print(f"  {stats_text(stats)}")
            continue
        pulled.append(job.entry)
        notes.append(note)
        msgs.append(msg)
        paths |= done_paths
    if len(pulled) > 1:       # one: said with the hint to commit
        for entry, note in zip(pulled, notes):
            print(f"{entry.shown}: {paint('updated', 'green')} ({note})")
    if args.all and not done and rc == EXIT_OK:
        print(paint("everything up to date", "green"))
    if worktree_only:
        reg.finish(stage=False)
    if pulled:
        reg.finish()          # .git-assetsync written and staged once, for all
        # staged only, like `git merge --squash`: one proposed message for all
        name = pulled[0].shown if len(pulled) == 1 else entries_text(pulled)
        staged = repo.git(["diff-index", "--cached", "--name-only", "-z", "HEAD"], check=False)
        if staged.returncode == 0 and not set(out(staged).split("\0")) & (paths | {REGISTRY}):
            # e.g. pull --overwrite discarding uncommitted changes only
            print(f"{name}: {paint('restored', 'green')} - the same as committed, nothing to "
                  "commit")
        else:
            report_staged(repo, name, pull_message(pulled, msgs), paint("updated and staged", "green")
                          + (f" ({notes[0]})" if len(pulled) == 1 else ""))
    for st in [] if args.worktree else hints:   # after pull --release: the selection stays
        one_off_hint(ctx, st)
    return rc


def given_source(reg, args):
    """(url, spec, name) for add, set --source and filter test: the source
    args.source names - a [source] or a URL (owner/repo: github.com) - and
    the release selection the options ask for. name: of its [source] (one
    per URL), None if there is none yet (add creates it, with --type). The
    type of an existing source is changed with 'source set' only."""
    spec = {"release": args.release, "prerelease": "true" if args.prerelease else None}
    spec = {k: v for k, v in spec.items() if v}
    if args.source in reg.sources:            # name of an existing [source]
        url, name = reg.sources[args.source].get("url"), args.source
        if not url:
            raise FsError(f'[source "{args.source}"] in {REGISTRY} has no url')
    else:
        url = source_url(args.source)
        name = reg.find_source(url)
    kind = reg.sources[name].get("type") if name else None
    if args.type and name and args.type != kind:
        raise FsError(f"source {name} is of type {kind or '(derived from the host)'} - change "
                      f"it with 'git assetsync source set {name} --type {args.type}'")
    if kind or args.type:
        spec["type"] = kind or args.type
    return url, spec, name


def large_binary_hint(repo, rels):
    """Warn about big binary files that are not stored in Git LFS: each
    update adds another copy of them to the history."""
    big = []
    for rel in rels:
        path = repo.top / rel
        if path.stat().st_size >= LFS_HINT_SIZE:
            with open(path, "rb") as f:
                if b"\0" in f.read(8000):
                    big.append(rel)
    lfs = set()
    if big:                   # one check-attr for all: <path> NUL filter NUL <value> NUL
        p = repo.git(["check-attr", "-z", "--stdin", "filter"],
                     data="\0".join(big).encode("utf-8"))
        words = p.stdout.decode("utf-8", "replace").split("\0")
        lfs = {words[i] for i in range(0, len(words) - 2, 3) if words[i + 2] == "lfs"}
    shown = 0
    for rel in big:
        if rel in lfs:
            continue
        size = (repo.top / rel).stat().st_size
        shown += 1
        if shown <= 3:
            warn(f"{rel} is a binary file of {size // 1024} KiB, not stored in Git LFS - every "
                 f"update adds a copy to the history; consider 'git lfs track {path_arg(repo, rel)}' "
                 "(before committing)")
    if shown > 3:
        warn(f"... and {shown - 3} more such files")


class StepOption(argparse.Action):
    """A step option of filter add / set: collected in args.steps in the
    order given on the command line."""

    def __call__(self, parser, namespace, values, option_string=None):
        steps = getattr(namespace, "steps", None) or []
        steps.append((self.dest, values))
        namespace.steps = steps


def filter_steps(args):
    """Filter steps from the options of filter add / set: one per option, in
    the order given. None if none are given."""
    steps = []
    for kind, value in getattr(args, "steps", None) or []:
        if kind == "strip":
            if value < 1:
                raise FsError("--strip needs a number of at least 1")
            steps.append(f"strip {value}")
        else:       # extract, subdir, include, exclude, move, copy, apply, changelog, ...
            steps.append(shlex.join([kind] + ([value] if isinstance(value, str) else list(value))))
    for step in steps:
        parse_step(step)
    return steps or None


def cmd_add(ctx, repo, args):
    reg = Registry(repo)
    target = repo.user_path(args.path)
    rel = repo.rel(target)
    is_dir = args.path.endswith(("/", "\\")) or target.is_dir()
    kind, shown_rel = ("dir", rel + "/") if is_dir else ("file", rel)
    problem = path_problem(rel) if rel != "." else "is the repository itself"
    if problem:
        raise FsError(f"cannot add '{rel}': {problem}")
    if is_dir and target.exists() and not target.is_dir():
        raise FsError(f"cannot add '{shown_rel}': is a file")
    if rel in reg.files and not args.force:
        raise FsError(f"'{rel}' is already synced (use --force to replace its entry)")
    if rel in reg.files and reg.section(rel) != kind:
        raise FsError(f"'{rel}' is synced as a {'directory' if reg.section(rel) == 'dir' else 'file'}"
                      f" - remove its entry with 'git assetsync unlink {path_arg(repo, rel)}' first")
    others = reg.overlapping(rel, exclude=rel)
    if others:
        raise FsError(f"cannot add '{shown_rel}': overlaps with the entry for "
                      f"{', '.join(others)} - entries must not overlap")
    # like cp: the directory it goes into must be there (a directory entry's
    # own may be new); pull and restore make what is missing, as git checkout
    parent = repo.rel(target.parent)
    if target.parent.exists() and not target.parent.is_dir():
        raise FsError(f"cannot add '{shown_rel}': '{parent}' is not a directory")
    if not target.parent.is_dir():
        raise FsError(f"directory '{parent}' does not exist")
    reg.need_filter(args.filter)
    steps = named_steps(args.filter) if args.filter else []
    patterns = asset_option(args)
    excludes = given_patterns(args.exclude_asset, "--exclude-asset")
    url, spec, named = given_source(reg, args)
    check_sourcecode(url, spec.get("type"), args.sourcecode)
    origin, release = ctx.release(url, spec)
    assets = entry_assets(origin, release, patterns, args.sourcecode, excludes)
    name = named or reg.source_name(url)
    if not args.asset and not args.no_asset and len(assets) > 1 and (is_dir or steps):
        print(f"{shown_rel}: {'' if excludes else 'all '}{plural(len(assets), 'asset')} of "
              f"{name} {release.tag}: "
              + ", ".join(a.name + (f" ({human_size(a.size)})" if a.size is not None else "")
                          for a in assets), flush=True)
    # what an entry being replaced has from its release may go; anything else (files
    # of others in the way, local modifications) only with --overwrite
    base, old_blob = (), None
    if rel in reg.files and Entry(reg, rel).blob:
        old_entry = Entry(reg, rel)
        old_blob = old_entry.blob
        if not is_dir:
            base = {rel}      # its file: what its release gave
        else:                 # the files it has from its release: replaced or deleted
            base = base_paths(repo, old_entry)
            if base is None:
                try:
                    base = ensure_base(repo, reg, old_entry)
                except FsError as e:
                    if not args.overwrite:
                        raise FsError(f"'{shown_rel}': {e} - with --overwrite the new files "
                                      "are added, none deleted")
                    warn(f"{shown_rel}: {e} - adding the new files, deleting none")
            base = base or ()
            ei = layer_entry(repo, old_entry, "index")
            if not args.worktree and ei is not None and ei.blob and ei.blob != old_blob:
                try:          # those the index has go too
                    base = set(base) | ensure_base(repo, ei.reg, ei)
                except FsError as e:
                    if not args.overwrite:
                        raise FsError(f"'{shown_rel}': {e} (as staged) - with --overwrite the "
                                      "new files are added, none deleted")
                    warn(f"{shown_rel}: {e} (as staged) - deleting none of its files")
        if not args.overwrite:
            old = State(entry=old_entry, rel=rel)
            with repo.scratch():      # only looks
                local_state(repo, old)
            if old.local == "modified" or old.local == "missing" and others_modified(repo, old):
                raise FsError(f"'{shown_rel}' has local modifications - use --overwrite to "
                              "discard them")
    new = SimpleNamespace(shown=shown_rel, rel=rel, target=target, is_dir=is_dir,
                          blob=old_blob, steps=steps)
    old_tree = old_blob if is_dir and base and repo.has_tree(old_blob or "") else None
    with ExitStack() as keep:
        digest, files = filtered_files(repo, reg, new, origin, release, assets, keep)
        mode = None if is_dir else git_mode(files[rel][1])
        base = install_entries(repo, [(new, files, base, args.overwrite)],
                               worktree_only=args.worktree)[0][rel]
    if isinstance(base, FsError):
        raise base
    stats = tree_stats(repo, old_tree, base) if is_dir else None
    if args.dry_run:
        print(f"would add {shown_rel} from {name} {release.tag} "
              f"({', '.join(a.name for a in assets)}, {spec_text(spec)}"
              + (f", filter {args.filter}" if args.filter else "") + ")")
        if stats:
            print(f"  {stats_text(stats)}")
        return EXIT_OK
    if rel in reg.files:
        reg.remove_file(rel, keep_source=named)
    name = named or reg.add_source(url, spec.get("type"))
    reg.new_entry(rel, kind)
    entry = Entry(reg, rel)
    for k, v in (("source", name), ("release", spec.get("release")),
                 ("prerelease", spec.get("prerelease")),
                 ("asset", shlex.join(patterns)), ("exclude-asset", shlex.join(excludes)),
                 ("sourcecode", args.sourcecode), ("filter", args.filter),
                 ("synced", release.tag), ("digest", digest), ("assetid", assets_id(assets)),
                 ("filterhash", filter_hash(steps, reg.filters, repo)), (BASE_KEY[kind], base),
                 ("mode", mode)):
        if v:
            entry.set(k, v)
    reg.whole.add(rel)                # staged with its files
    reg.finish(stage=not args.worktree)
    if args.worktree:         # file and entry: in the working tree only
        print(f"{paint('added', 'green')} {shown_rel} <- {name} {release.tag} "
              f"({', '.join(a.name for a in assets)}) - in the working tree only")
        return EXIT_OK
    large_binary_hint(repo, [f"{rel}/{n}" for n in repo.tree_names(base)] if is_dir else [rel])
    print(f"{paint('added', 'green')} {shown_rel} <- {name} {release.tag} "
          f"({', '.join(a.name for a in assets)})")
    if repo.git(["diff", "--cached", "--quiet", "HEAD", "--", lit(rel), REGISTRY],
                check=False).returncode == 0:
        print(f"{shown_rel}: entry and {'directory' if is_dir else 'file'} unchanged, "
              "nothing to commit")
        return EXIT_OK
    # staged only, like git add; the proposed message is prepared for the commit
    msg = "\n".join([f"{COMMIT_PREFIX}Add {shown_rel} from {name} {dated(release)}", ""]
                    + release_lines(release, assets, args.filter, stats)) + "\n"
    report_staged(repo, shown_rel, msg, paint("staged", "green"))
    return EXIT_OK


def registry_problems(reg):
    """Gaps in the registry that status (or pull) would report, as text."""
    problems = []
    used = {v.get("source") for v in reg.files.values()}
    for name, src in sorted(reg.sources.items()):
        if not src.get("url"):
            problems.append(f'[source "{name}"] has no url')
        else:
            try:
                platform_of(src["url"], src.get("type"), remote=True)
            except FsError as e:
                problems.append(f'[source "{name}"]: {e}')
        if name not in used:
            problems.append(f'[source "{name}"] is not used by any file')
    for name in sorted(reg.filters):
        try:
            expand_steps(named_steps(name), reg.filters)
        except FsError as e:
            problems.append(f'[filter "{name}"]: {e}')
    reported = set()
    for rel in sorted(reg.files):
        v, kind = reg.files[rel], reg.section(rel)
        sect = f'[{kind} "{rel}"]'
        problem = path_problem(rel)
        if problem:
            problems.append(f"{sect}: {problem}")
            continue
        if reg.kinds.get(rel) == "both":
            problems.append(f'[file "{rel}"] and [dir "{rel}"] both exist')
        for other in reg.overlapping(rel, exclude=rel):
            if (other, rel) not in reported:
                reported.add((rel, other))
                problems.append(f"{sect} overlaps with the entry for {other}")
        if not v.get("source"):
            problems.append(f"{sect} has no source")
        elif v["source"] not in reg.sources:
            problems.append(f'{sect}: no [source "{v["source"]}"]')
        if v.get("filter") and v["filter"] not in reg.filters:
            problems.append(f'{sect}: no [filter "{v["filter"]}"]')
        # without both: not synced yet (pull takes the release); without synced
        # only: its source or asset changed (set)
        if v.get("synced") and not v.get(BASE_KEY[kind]):
            problems.append(f"{sect} has synced but no {BASE_KEY[kind]} (what it was synced "
                            "with) - pull takes the release again")
    return problems


def cmd_edit(ctx, repo, args):
    """Open .git-assetsync in the editor (git's: GIT_EDITOR, core.editor,
    VISUAL, EDITOR), then check it and stage what changed (see Registry.stage)."""
    path = repo.top / REGISTRY
    if not path.exists():
        raise FsError(f"no {REGISTRY} yet - take files from release assets with "
                      "'git assetsync add'")
    before = path.read_bytes()
    try:
        registry_rows(repo)
        conflict = False
    except FsError:           # a merge conflict: resolved here, staged as a whole (git add)
        conflict = True
    p = git(["config", "-f", path, "--list", "-z"], check=False)
    old = {} if p.returncode else config_items(p.stdout)
    # run like git runs its editor ('git config --edit' exits with 0 even if
    # the editor fails): GIT_EDITOR, core.editor, VISUAL, EDITOR, via sh
    editor = out(repo.git(["var", "GIT_EDITOR"]))
    if subprocess.run(shell_command() + ["-c", f'{editor} "$@"', editor, REGISTRY],
                      cwd=repo.top).returncode:
        raise FsError("the editor failed; nothing staged")
    if path.exists() and path.read_bytes() == before and not conflict:
        print(f"{REGISTRY}: no changes")
        return EXIT_OK
    if conflict:
        p = git(["config", "-f", path, "--list", "-z"], check=False)
        if p.returncode or re.search(rb"^(<<<<<<<|>>>>>>>)", path.read_bytes(), re.M):
            raise FsError(f"{REGISTRY} still has conflicts or can't be parsed - not staged; "
                          "fix it with 'git assetsync edit'")
        if args.worktree:
            print(f"{REGISTRY}: conflict resolved in the working tree - 'git add {REGISTRY}' "
                  "stages it")
            return EXIT_OK
        repo.git(["add", "--", REGISTRY])
        repo.rows_checked = False
        print(f"{REGISTRY}: conflict resolved and staged")
        return EXIT_OK
    try:
        reg = Registry(repo)
    except FsError as e:
        raise FsError(f"{e} - not staged; fix it with 'git assetsync edit'")
    for problem in registry_problems(reg):
        warn(f"{REGISTRY}: {problem}")
    changed = {k.rpartition(".")[0] for k in set(old) | set(reg.items)
               if old.get(k) != reg.items.get(k)}
    if not changed:
        print(f"{REGISTRY}: only comments or layout changed - nothing staged")
        return EXIT_OK
    order = list(dict.fromkeys(k.rpartition(".")[0] for k in list(reg.items) + list(old)))
    for section in sorted(changed, key=order.index):      # staged as changes, see stage()
        want = section_items(reg.items, section)
        if not want:
            reg.done.append(("--remove-section", section))
        for key, values in want.items():
            if values != old.get(key):
                reg.done.append(("--set-all", key) + tuple(values))
        reg.done += [("--unset-all", k) for k in section_items(old, section) if k not in want]
    reg.finish(stage=not args.worktree)
    print(f"{REGISTRY} {registry_done(False)}" if args.worktree else REGISTRY_STAGED)
    return EXIT_OK


def set_command(repo, e):
    """The set command that gives entry e as it is, every aspect given: run
    again it changes nothing."""
    words = ["git", "assetsync", "set", shown(repo, e.shown), "--source", e.url]
    if e.source.get("type"):
        words += ["--type", e.source["type"]]
    words += ["--release", e.v["release"]] if e.v.get("release") else ["--latest"]
    words.append("--prerelease" if is_true(e.v.get("prerelease")) else "--no-prerelease")
    words += [w for p in e.asset for w in ("--asset", p)] or ["--no-asset"]
    words += [w for p in e.exclude_asset for w in ("--exclude-asset", p)] or \
        ["--no-exclude-asset"]
    words += ["--sourcecode", e.sourcecode] if e.sourcecode else ["--no-sourcecode"]
    words += ["--filter", e.filter] if e.filter else ["--no-filter"]
    return shlex.join(words)


def cmd_set(ctx, repo, args):
    """Change entries - their source, release selection, asset or filter -
    where add would need --force. Only .git-assetsync is changed (and
    staged); pull then updates the files. The base (blob, digest) is kept,
    so local modifications stay recognized; with another source or asset,
    which release asset the file comes from is unknown until the next pull
    (synced removed). Without options: each entry as the set command that
    gives it."""
    select = args.release is not None or args.latest or args.prerelease is not None
    change = changes(args)
    if args.list and (args.paths or change):
        raise FsError("--list takes no PATH and no options")
    if not args.list and not args.paths:
        raise FsError("give the entries to change or show (PATH...), or --list for all")
    if args.type and not args.source:
        raise FsError("--type goes with --source (the type of a source: 'git assetsync "
                      "source set NAME --type ...')")
    reg = Registry(repo)
    entries = select_entries(repo, reg, args.paths, whole=change)
    if not change:
        rc = EXIT_OK
        for e in entries:
            try:
                print(set_command(repo, e))
            except FsError as err:
                error(f"{e.shown}: {err}")
                rc = EXIT_ERROR
        return rc
    reg.need_filter(args.filter)
    patterns = {key: [] if none else given_patterns(given, f"--{key}")     # {key: [new]}
                for key, given, none in (("asset", args.asset, args.no_asset),
                                         ("exclude-asset", args.exclude_asset,
                                          args.no_exclude_asset))
                if given is not None or none}
    reg.dry_run = args.dry_run
    # another project (fork, moved) or [source]
    url, spec, named = given_source(reg, SimpleNamespace(
        source=args.source, release=None, prerelease=None, type=args.type)) \
        if args.source else ("", {}, None)
    if args.source:
        platform_of(url, spec.get("type"))       # a usable URL and type
    for e in entries:
        sourcecode = None if args.no_sourcecode else args.sourcecode or e.sourcecode
        assets = patterns["asset"] if "asset" in patterns else \
            entry_patterns(e, "asset") if args.no_sourcecode else None
        if not sourcecode and assets == []:
            raise FsError(f"{e.shown}: would take nothing - give --asset")
        if sourcecode and (args.sourcecode or args.source):
            if args.source:
                check_sourcecode(url, spec.get("type"), sourcecode)
            else:
                check_sourcecode(e.url, e.spec.get("type"), sourcecode)
    would = "would: " if args.dry_run else ""
    changed = False
    if args.source:
        target = named or reg.source_name(url)
        for e in [e for e in entries if e.name != target]:
            old, other_url = e.name, norm_url(e.url) != norm_url(url)
            print(f"{would}{e.shown}: source {old} -> {target}" + ("" if named else f" ({url})"))
            target = reg.add_source(url, spec.get("type"))
            e.set("source", target)
            if other_url:     # another project: which of its assets is not known yet
                e.set("synced", None)
            if old in reg.sources and not reg.source_files(old):
                reg.remove_source(old)
            changed = True
    if select:
        for e in entries:
            old = {k: e.v[k] for k in SPEC_KEYS if e.v.get(k)}
            new = dict(old)
            if args.release is not None:
                new["release"] = args.release
            if args.latest:
                new.pop("release", None)
            if args.prerelease is not None:
                if args.prerelease:
                    new["prerelease"] = "true"
                else:
                    new.pop("prerelease", None)
            if new != old:
                print(f"{would}{e.shown}: {spec_text(old)} -> {spec_text(new)}")
                for k in SPEC_KEYS:
                    e.set(k, new.get(k))
                changed = True
    for key, new in patterns.items():
        for e in entries:
            old = entry_patterns(e, key)          # unreadable (None): replaced
            if old is None or set(old) != set(new):
                print(f"{would}{e.shown}: {key} {patterns_text(e, key) or '(none)'} -> "
                      f"{shlex.join(new) or '(none)'}")
                e.set(key, shlex.join(new) if new else None)
                e.set("synced", None)
                changed = True
    if args.sourcecode or args.no_sourcecode:
        for e in entries:
            if (e.sourcecode or None) != args.sourcecode:
                print(f"{would}{e.shown}: source code {e.sourcecode or '(none)'} -> "
                      f"{args.sourcecode or '(none)'}")
                # its assets written (as given, or as before - also when read
                # as '*'): with sourcecode, no asset would mean none
                assets = patterns["asset"] if "asset" in patterns else e.asset
                e.set("asset", shlex.join(assets) or None)
                e.set("sourcecode", args.sourcecode)
                e.set("synced", None)
                changed = True
    if args.filter or args.no_filter:
        for e in entries:
            if e.filter != args.filter:
                print(f"{would}{e.shown}: filter {e.filter or '(none)'} -> "
                      f"{args.filter or '(none)'}")
                e.set("filter", args.filter)
                changed = True
    if not changed:
        print("nothing to change")
    elif not args.dry_run:
        reg.finish(stage=not args.worktree)
        print(pending_note(any(may_pull(repo, e) for e in entries), not args.worktree))
    return EXIT_OK


def registry_done(staged):
    """How a command that changes only the registry says it is written:
    staged, or (-W) in the working tree only."""
    return "staged" if staged else "changed in the working tree only"


def pending_note(pending, staged):
    """What set, filter set and source set say at the end: staged (-W: in
    the working tree only) - and if pull has something to do, so, with how
    to see it (advice.statusHints)."""
    if not pending:
        return f"{REGISTRY} {registry_done(staged)}"
    pull = "pull" if staged else "pull -W"      # -W: pull would stage the try
    hint = f" ({REGISTRY_PENDING_HINT.format(pull=pull)})" \
        if config_bool("advice.statusHints", True) else ""
    return f"{REGISTRY} {registry_done(staged)} - pending until {pull}{hint}"


def may_pull(repo, entry):
    """After set: may pull have something to do for the entry - known
    offline? Not if it is pinned to the release it is synced with, with the
    same assets and filter."""
    if not entry.synced or filter_hash(entry.steps, entry.reg.filters, repo) != entry.filterhash:
        return True
    tag = entry.spec.get("release")
    return not (tag and not is_pattern(tag) and tag == entry.synced)


def human_size(n):
    """'512 bytes' / '1.2 KiB' / '3.4 MiB' / '1.1 GiB'."""
    if n is None:
        return ""
    for unit in ("bytes", "KiB", "MiB"):
        if n < 1024:
            return f"{n} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GiB"


def filtered_files(repo, reg, entry, origin, release, assets, keep, st=None):
    """Filter the assets of release for an entry: (digest, {path in the
    repository: (file, executable)}), the files kept (keep: an ExitStack)
    until stored or installed, for many entries at once. st: gets what a
    changelog step read (pull's commit message)."""
    problem = too_many_assets(entry, assets)
    if problem:
        raise NamedError(f"{entry.shown}: {problem}")
    trusted = ensure_trusted(repo, entry.steps, reg.filters)
    env = {"ASSETSYNC_RELEASE": release.tag, "ASSETSYNC_SOURCE": origin.label,
           "ASSETSYNC_ENTRY": entry.shown}
    work = keep.enter_context(Work(entry.shown, repo.top, env, trusted))
    files, digest = entry_files(origin, release, assets, entry.steps, reg.filters, work)
    if st:
        st.changelog = work.changelog
    if not entry.is_dir:
        return digest, {entry.rel: f for f in one_file(files, entry).values()}
    return digest, {f"{entry.rel}/{name}": f for name, f in files.items()}


def stored_items(repo, groups):
    """[[(mode, id, path)]] of groups of files {path: (file, executable)}, as
    `git add` would store them - with one git add for all (add_files())."""
    ids = repo.add_files({path: src for files in groups for path, (src, _) in files.items()})
    return [[(git_mode(executable), ids[path], path)
             for path, (_, executable) in sorted(files.items())] for files in groups]


def filter_items(repo, reg, entry, origin, release, assets):
    """Filter the assets of release for an entry, without touching the working
    tree or the index: (digest, [(mode, id, path)]) - the files as `git add`
    would store them at their paths in the repository."""
    with ExitStack() as keep:
        digest, files = filtered_files(repo, reg, entry, origin, release, assets, keep)
        return digest, stored_items(repo, [files])[0]


def verify_plan(repo, reg, entry, keep):
    """What verify compares for an entry: (release, filtered files) - or
    (ok, text) at once (None: nothing to verify; False: the assets differ)."""
    if not entry.synced or not entry.blob:
        return None, "not synced yet, nothing to verify"
    expand_steps(entry.steps, reg.filters)
    if filter_hash(entry.steps, reg.filters, repo) != entry.filterhash:
        return None, "its filter changed since the sync - pull first, then verify"
    origin = platform_of(entry.url, entry.spec.get("type"))
    release = origin.by_tag(entry.synced)
    if not release:
        raise FsError(f"release {entry.synced} of {origin.label} no longer exists")
    assets = entry_assets(origin, release, entry.asset, entry.sourcecode, entry.exclude_asset)
    digest, files = filtered_files(repo, reg, entry, origin, release, assets, keep)
    if digest != (entry.digest or "").lower():
        return False, (f"the assets of {release.tag} differ from those it was synced with "
                       "(re-uploaded?)")
    return release, files


def verify_compare(repo, entry, release, items, keeps):
    """(ok, text) of comparing what the assets give again (items) with the
    recorded base. keeps: a directory's base that isn't here, kept if it
    is what they give."""
    st = State(entry=entry, rel=entry.rel)
    verified, differs = (True, f"verified ({release.tag})"), f"differs from what {release.tag} gives now"
    if keeps:                 # exactly the recorded tree: now it is here, kept
        if release_tree(repo, entry.rel, items) != entry.blob:
            return False, differs
        with repo.real():     # its files are stored there (cmd_verify)
            repo.keep_tree(release_tree(repo, entry.rel, items))
        return verified
    drop = set()
    if entry.only is not None:          # some files of a directory: those
        def given(p):
            return any(is_below(p, o) for o in entry.only)
        items = [i for i in items if given(i[2])]
        drop = {p for _, _, p in base_files(repo, entry) or [] if not given(p)}
    if items_match_base(repo, st, items, drop):
        return verified
    if not entry.is_dir:
        return False, differs
    base = {p: (m, o) for m, o, p in base_files(repo, entry) or [] if p not in drop}
    new = {p: (m, o) for m, o, p in items}
    changes = [f"\t{'A' if p not in base else 'D' if p not in new else 'M'}\t{p[len(entry.rel) + 1:]}"
               for p in sorted(set(base) | set(new)) if base.get(p) != new.get(p)]
    return False, f"{differs}:\n" + "\n".join(changes)


def cmd_verify(ctx, repo, args):
    """Are the entries reproducible, as the working tree has them (a clean
    checkout: the committed state)? Filters the assets each entry was
    synced with again and compares the result with its base - the
    results of all stored at once; only looks (scratch()), except for a
    directory's base it gets again, which is kept."""
    reg = Registry(repo)
    rc = EXIT_OK
    entries = select_entries(repo, reg, args.paths)
    if not entries:
        print(f"no synced files ({REGISTRY} not found or empty)")
    results = []              # (entry, (ok, text) | FsError | (release, files, keeps))
    with repo.scratch(), ExitStack() as keep:
        for entry in entries:
            try:
                problem = path_problem(entry.rel)
                if problem:
                    raise FsError(problem)
                keeps = bool(entry.is_dir and entry.blob and not repo.has_tree(entry.blob))
                plan = verify_plan(repo, reg, entry, keep)
                results.append((entry, plan + (keeps,) if isinstance(plan[1], dict) else plan))
            except FsError as e:
                results.append((entry, e))
        todo = [r for _, r in results if isinstance(r, tuple) and len(r) == 3]
        # a base to keep: its files stored in the repository, not in scratch()
        with repo.real():
            kept = iter(stored_items(repo, [files for _, files, keeps in todo if keeps]))
        other = iter(stored_items(repo, [files for _, files, keeps in todo if not keeps]))
        items = iter([next(kept) if keeps else next(other) for _, _, keeps in todo])
        for entry, result in results:
            if args.verbose:
                print(f"{entry.shown}: {paint(origin_text(entry), 'dim')}", flush=True)
            try:
                if isinstance(result, FsError):
                    raise result
                ok, text = verify_compare(repo, entry, result[0], next(items), result[2]) \
                    if len(result) == 3 else result
            except FsError as e:
                error(entry_error(entry, e))
                rc = EXIT_ERROR
                continue
            style = "green" if ok else "dim" if ok is None else "boldred"
            first, _, rest = text.partition("\n")
            print(f"{entry.shown}: {paint(first, style)}" + (f"\n{rest}" if rest else ""))
            if ok is False:
                rc = max(rc, EXIT_PENDING)
    return rc


def describe_cached(item):
    _, size, used, names = item
    what = names[0] + (f" (+{len(names) - 1} more)" if len(names) > 1 else "") if names else \
        paint("(no details)", "dim")
    return f"{human_size(size):>10}  {time.strftime('%Y-%m-%d', time.localtime(used))}  {what}"


def cmd_cache(args):
    """Show, list and clean up the download cache (shared by all
    repositories of this user)."""
    root = cache_root()
    action = args.action
    if action == "dir":
        print(root)
        return EXIT_OK
    if action == "list":
        files = cache_files()
        for item in files:
            print(describe_cached(item))
        if not files:
            print(f"the download cache is empty ({root})")
        return EXIT_OK
    if action in ("prune", "clear"):
        if action == "clear":
            removed = prune_cache(None, None, args.dry_run, grace=False, everything=True)
        else:             # 0 (off): no limit, as in the configuration
            max_age, max_size = cache_limits()
            if args.older_than is not None:
                max_age = age_limit(args.older_than, "--older-than")
            if args.max_size is not None:
                max_size = size_limit(args.max_size)
            if max_age is None and max_size is None:
                print("no limits set (assetsync.cacheMaxAge, assetsync.cacheMaxSize) - "
                      "nothing to do")
                return EXIT_OK
            removed = prune_cache(max_age, max_size, args.dry_run)
        verb = "would remove" if args.dry_run else "removed"
        for item in removed:
            print(f"{verb} {describe_cached(item).lstrip()}")
        size = sum(s for _, s, _, _ in removed)
        # kept only because they were just used (prune never removes those)
        recent = action == "prune" and \
            any(time.time() - used < CACHE_GRACE for _, _, used, _ in cache_files())
        print(f"{verb} {plural(len(removed), 'file')} ({human_size(size)}) from the download "
              f"cache" + (" - files used in the last minutes are kept" if recent else ""))
        return EXIT_OK
    files = cache_files()
    max_age, max_size = cache_limits()
    print(f"{root}: {plural(len(files), 'file')}, {human_size(sum(s for _, s, _, _ in files))}")
    limits = ([f"files unused for {max_age} days" if max_age is not None else ""] +
              [f"the least recently used above {human_size(max_size)}"
               if max_size is not None else ""])
    limits = [x for x in limits if x]
    print("cleaned up automatically: " + (" and ".join(limits) if limits else "never")
          + " (assetsync.cacheMaxAge, assetsync.cacheMaxSize)")
    return EXIT_OK


def cmd_releases(ctx, repo, args):
    """source releases: the releases of a source or project newest first,
    marked: latest (as the platform says), prerelease, and which
    entries of this repository select them - a help for add and set."""
    reg = Registry(repo) if repo else None
    if reg and args.source in reg.sources:
        url, kind = reg.sources[args.source].get("url", ""), reg.sources[args.source].get("type")
    else:
        url, kind = source_url(args.source), args.type
    origin = platform_of(url, kind)
    # one more than shown: to know whether there are more (--release: all)
    rels = origin.releases(None if args.all or args.release else args.max_count + 1)
    if args.release:
        rels = [r for r in rels if fnmatch.fnmatchcase(r.tag, args.release)]
    # first: the selections may list all releases, then their count is known
    selected = selected_by(ctx, reg, url, set()) if rels and (args.all or args.max_count) else {}
    complete = origin.listed is not None
    show_releases(origin, rels if args.release or not complete else origin.listed, complete,
                  args, selected)
    return EXIT_OK


def cmd_entry_releases(ctx, repo, args):
    """releases [PATH...]: per entry the releases its selection lets it take
    (marked as by source releases), with --assets the assets it takes."""
    reg, warned, selected, rc = Registry(repo), set(), {}, EXIT_OK
    entries = select_entries(repo, reg, args.paths)
    if not entries:
        print(f"no synced files ({REGISTRY} not found or empty)")
    for i, e in enumerate(entries):
        if i:
            print()
        print(f"{paint(e.shown, 'bold')}: {spec_text(e.spec)} of {e.name}")
        try:
            origin = platform_of(e.url, e.spec.get("type"))
            rule, pre = e.spec.get("release"), is_true(e.spec.get("prerelease"))
            rels = [r for r in [origin.by_tag(rule)] if r] if rule and not is_pattern(rule) \
                else [r for r in origin.releases() if may_take(r, rule, pre)]
            if rels and (args.all or args.max_count) and norm_url(e.url) not in selected:
                selected[norm_url(e.url)] = selected_by(ctx, reg, e.url, warned)
            show_releases(origin, rels, True, args, selected.get(norm_url(e.url), {}), e)
        except FsError as err:
            error(f"{e.shown}: {err}")
            rc = EXIT_ERROR
    return rc


def selected_by(ctx, reg, url, warned):
    """{tag: [entries shown]}: which entries of the source URL select which
    release; warned: the entries whose selection fails, warned of once."""
    selected = {}
    for e in reg.entries() if reg else []:
        if norm_url(e.url) == norm_url(url):
            try:
                selected.setdefault(ctx.release(url, e.spec)[1].tag, []).append(e.shown)
            except FsError as err:
                if e.rel not in warned:
                    warned.add(e.rel)
                    warn(f"{e.shown}: {err}")
    return selected


def show_releases(origin, rels, complete, args, selected, entry=None):
    """Print releases newest first (at most --max-count, then how many
    more if complete says the count is known), marked, selected by whom
    (see selected_by()); with -v their descriptions, with --assets their
    assets - those entry takes, with an entry."""
    rels = sorted(rels, key=lambda r: r.order, reverse=True)
    if isinstance(origin, LocalFolder):
        print(paint(f"releases in the local folder {origin.place} (git assetsync source map)", "cyan"))
    if not rels:
        print(f"no {'matching ' if entry or getattr(args, 'release', None) else ''}releases in "
              f"{origin.where}")
        return
    more = 0 if args.all else len(rels) - args.max_count
    if more > 0:
        rels = rels[:args.max_count]      # --max-count 0: none, as git log -n 0
    latest = origin.latest() if rels else None
    width = max((len(r.tag) for r in rels), default=0)
    for r in rels:
        flags = (["latest"] if latest and r.tag == latest.tag else []) + \
            ([("upcoming" if isinstance(origin, GitLab) else "prerelease")] if r.prerelease
             else []) + \
            ([f"selected by {and_list(selected[r.tag][:3] + ([f'{len(selected[r.tag]) - 3} more'] if len(selected[r.tag]) > 3 else []))}"]
             if r.tag in selected else [])
        title = r.title if r.title and r.title != r.tag else ""
        line = f"{paint(f'{r.tag:<{width}}', 'yellow')}  {r.date[:10] or '-':<10}  {title}"
        print(line.rstrip() + (f"  {paint('(' + ', '.join(flags) + ')', 'cyan')}"
                               if flags else ""))
        if args.verbose:
            for note in clean_notes(r.notes):
                print(f"    {note}".rstrip())
        if args.assets:
            assets = r.assets
            if entry:
                assets = entry_assets(origin, r, entry.asset, entry.sourcecode,
                                      entry.exclude_asset, listing=True)
            aw = max([len(a.name) for a in assets] or [0])
            for a in assets:
                print(f"    {a.name:<{aw}}  {human_size(a.size)}".rstrip())
            if not assets:
                print(f"    (no {'matching ' if entry else ''}assets)")
    if more > 0:
        print(paint(f"({f'{more} ' if complete else ''}more: --all lists them)", "cyan"))


def and_list(items):
    items = list(items)
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else "".join(items)


def write_files(repo, items):
    """Write the blobs of items (mode, id, path) to the working tree as `git
    checkout` would (filters, line endings, executable bits) - with one
    checkout-index from a temporary index, for all."""
    if not items:
        return
    for _, _, path in items:
        if (repo.top / path).is_dir():
            raise FsError(f"'{path}' is a directory in the working tree")
    with repo.temp_index() as env:
        repo.git(["update-index", "-z", "--index-info"], env=env,
                 data="".join(f"{m} {o}\t{path}\0" for m, o, path in items).encode("utf-8"))
        repo.git(["checkout-index", "-a", "-f"], env=env)


def restore_sources(repo, entry, staged, worktree):
    """{side: the entry of the layer below (None: none there)} - the working
    tree from the index, the index (with -S -W the working tree too) from
    HEAD (R2)."""
    sources = {}
    if staged:
        sources["index"] = layer_entry(repo, entry, "head")
    if worktree:
        sources["worktree"] = sources["index"] if staged else layer_entry(repo, entry, "index")
    return sources


def below_files(repo, entry, layer, paths, index):
    """{path: (mode, id)} of the files the layer ('head', 'index') has at
    these paths of the entry. index: the index's items."""
    if layer == "index":
        return at_paths(index, paths)
    return at_paths(head_items(repo, entry, repo.head_entry(entry.rel), paths), paths)


def restore_plan(repo, entry, sources, staged, index):
    """What restore would do for an entry: the layer gets, for the entry,
    what the layer below has (R2) - the files of the entry there as its
    base gives them; at the paths of its own entry's other files of the
    release what that layer has (a file of others), or none (they go). ({side:
    (base items of the source, what the side has now at those paths, the
    files of others to write [(mode, id, path)], the paths to delete)},
    the blobs to look at more closely - those differing). index: the
    index's items. Some files of a directory (entry.only): those only."""
    def given(p):
        return entry.only is None or any(is_below(p, o) for o in entry.only)
    plan = {}
    for side, src in sources.items():
        lower = "head" if side == "index" or staged else "index"
        mine = entry if side == "worktree" else layer_entry(repo, entry, "index")
        base = [i for i in base_files(repo, src) or [] if given(i[2])] if src is not None else []
        paths = {p for _, _, p in base}
        rest = set()
        if mine is not None:        # the files it has from its release there
            rest = {p for p in ({p for _, _, p in base_files(repo, mine) or []} if entry.is_dir
                                else {entry.rel}) if given(p)} - paths
        below = below_files(repo, entry, lower, rest, index)
        if side == "index":
            have = {p: (m, o) for m, o, p in index if p in paths | rest}
        else:             # its files - in a directory not those of others there
            have = repo.worktree_items(paths | rest)
        put = [(m, o, p) for p, (m, o) in sorted(below.items()) if have.get(p) != (m, o)]
        plan[side] = (base, have, put, {p for p in rest - below.keys() if p in have})
    check = {(oid, path) for base, have, _, _ in plan.values() for mode, oid, path in base
             if have.get(path) != (mode, oid)}
    return plan, check


def restore_fixes(repo, plan, now):
    """{side: [(mode, id, path)]} to write: the files that are neither their
    base blob nor that stored as it would be now (now: stored_now()), and
    the files of others to put back."""
    fixes = {}
    for side, (base, have, put, _) in plan.items():
        fix = [(mode, now[(oid, path)], path) for mode, oid, path in base
               if (oid, path) in now and have.get(path) not in ((mode, oid),
                                                                (mode, now[(oid, path)]))]
        if fix or put:
            fixes[side] = fix + put
    return fixes


def synced_values(target, src):
    """{attribute: value} that make the entry target synced with what src
    is: its keys of that, not those that select the release. With another
    project, other assets or source code selected, which release target's
    selection gave it is unknown: synced stays empty, as after set."""
    values = {k: getattr(src, k) or None for k in Committed.KEYS}
    if norm_url(target.url) != norm_url(src.url) or target.asset != src.asset or \
            target.exclude_asset != src.exclude_asset or target.sourcecode != src.sourcecode:
        values["synced"] = None
    return values


def synced_ops(target, src):
    """Changes (see edit_config) that make the entry target (in some layer's
    registry) synced with what src is (synced_values)."""
    section = f"{target.kind}.{target.rel}"
    return [(f"{section}.{key_name(target, k)}", v) if v else
            ("--unset-all", f"{section}.{key_name(target, k)}")
            for k, v in synced_values(target, src).items() if (v or "") != (getattr(target, k) or "")]


def key_name(entry, attr):
    """The key in the registry of an attribute of Entry (blob: blob or tree)."""
    return BASE_KEY[entry.kind] if attr == "blob" else attr


def staged_entry_ops(repo, entry, src):
    """Changes (see edit_config) of the staged registry that give it the
    entry as src (HEAD's; None: none) has it: synced as src where the index
    has the entry; else src's sections copied (with its [source] and
    filters, where the index hasn't them); no src: the entry removed (its
    [source]: see unused_staged_sources)."""
    ei, staged = layer_entry(repo, entry, "index"), repo.registry("index")
    if src is None:
        return [] if ei is None else [("--remove-section", f"{ei.kind}.{ei.rel}")]
    if ei is not None:
        return synced_ops(ei, src)
    items = src.reg.items
    return [("--set-all", k) + tuple(items[k])
            for section in entry_sections(src.reg, src.rel)
            if section == f"{src.kind}.{src.rel}" or not section_items(staged.items, section)
            for k in section_items(items, section)]


def unused_staged_sources(repo, removed):
    """Changes (see edit_config) that remove the [source]s of the staged
    registry only the entries removed (their paths) used."""
    staged = repo.registry("index")
    names = {staged.files[r].get("source") for r in removed if r in staged.files}
    return [("--remove-section", f"source.{n}") for n in sorted(names - {None})
            if n in staged.sources and not any(
                v.get("source") == n for r, v in staged.files.items() if r not in removed)]


def cmd_restore(ctx, repo, args):
    """Like `git restore`, from the layer below (R2): the working tree from
    the index, with --staged the index from HEAD, with -S -W both from HEAD.
    For each entry the layer gets what the layer below has: the entry
    synced as there (its selection stays; see 'set') - none there: it goes
    -, its files as the base there gives them; other files the entry had
    from its release go (the working tree: deleted, changed ones kept as
    objects; the index: unstaged), files of others are as there. Offline
    (unless the base of a directory must be got again, see ensure_base).
    What differs is found for all entries at once, and written at once."""
    reg = Registry(repo)
    worktree = args.worktree or not args.staged
    rc = EXIT_OK
    entries = select_entries(repo, reg, args.paths)
    prefetch_files(repo, entries)
    index = repo.index_items(*[e.rel for e in entries]) if entries else []
    plans = []
    for entry in entries:
        try:
            problem = path_problem(entry.rel)
            if problem:
                raise FsError(problem)
            if not entry.blob:
                raise FsError(f"not synced yet - use 'git assetsync pull "
                              f"{path_arg(repo, entry.shown)}'")
            sources = restore_sources(repo, entry, args.staged, worktree)
            # the bases needed: of the sources, and of the entries in the layers restored
            mine = ([entry] if worktree else []) + \
                ([layer_entry(repo, entry, "index")] if args.staged else [])
            pairs = list(zip([sources[s] for s in ("worktree", "index") if s in sources], mine))
            if entry.only is not None and any(
                    src is None or e is None or synced_ops(e, src) for src, e in pairs):
                # (its files from that base would not be the entry's; not in
                # the layer restored: the whole entry would come back)
                where = "HEAD" if args.staged else "the index"
                why = (f"not in {where}" if any(src is None for src, _ in pairs) else
                       "not in the index" if any(e is None for _, e in pairs) else
                       f"synced otherwise than in {where}")
                raise FsError(f"{why} - restore {path_arg(repo, entry.shown)} as a whole")
            for e in list(sources.values()) + mine:
                if e is not None and e.is_dir and e.blob:
                    ensure_base(repo, e.reg, e)
            plans.append((entry, sources) + restore_plan(repo, entry, sources, args.staged,
                                                         index))
        except FsError as e:
            error(entry_error(entry, e))
            rc = EXIT_ERROR
    try:
        now = repo.stored_now(set().union(*(check for *_, check in plans)))
    except FsError:           # one isn't available: which one, entry by entry
        now = {}
        for item in list(plans):
            try:
                now.update(repo.stored_now(item[3]))
            except FsError as e:
                error(f"{item[0].shown}: its synced version is not available ({e}) - get it "
                      f"again with 'git assetsync pull --overwrite {path_arg(repo, item[0].shown)}'")
                plans.remove(item)
                rc = EXIT_ERROR
    fixes = [(entry, sources, plan, restore_fixes(repo, plan, now))
             for entry, sources, plan, _ in plans]
    index = [i for *_, f in fixes for i in f.get("index", [])]
    written = [i for *_, f in fixes for i in f.get("worktree", [])]
    unstage = sorted(p for _, _, plan, _ in fixes if "index" in plan for p in plan["index"][3])
    delete = sorted(p for _, _, plan, _ in fixes if "worktree" in plan for p in plan["worktree"][3])
    # what pull gets again (the base of the entry in some layer) isn't lost
    keep_discarded(repo, find_discarded(repo, [path for _, _, path in written] + delete,
                                        [path for _, _, path in index] + unstage,
                                        synced=layer_bases(repo, [e for e, *_ in fixes])))
    try:                      # the working tree first: if that fails, nothing else changes
        write_files(repo, written)
    except FsError as e:
        error(str(e))
        return EXIT_ERROR
    for path in delete:
        (repo.top / path).unlink()
    if index:
        repo.git(["update-index", "-z", "--add", "--index-info"],
                 data="".join(f"{m} {o}\t{p}\0" for m, o, p in index).encode("utf-8"))
    if unstage:
        repo.git(["update-index", "-z", "--force-remove", "--stdin"],
                 data="\0".join(unstage).encode("utf-8"))
    staged_ops, unstaged_entries = [], set()
    for entry, sources, plan, f in fixes:
        sides, gone = set(f) | {side for side, p in plan.items() if p[3]}, set()
        if "index" in sources:
            ops = staged_entry_ops(repo, entry, sources["index"])
            staged_ops += ops
            if ops:
                sides.add("index")
            if sources["index"] is None and layer_entry(repo, entry, "index") is not None:
                gone.add("index")
                unstaged_entries.add(entry.rel)
        if "worktree" in sources:
            src = sources["worktree"]
            if src is None:
                reg.remove_file(entry.rel)
                sides.add("worktree")
                gone.add("worktree")
            elif synced_ops(entry, src):
                for k, v in synced_values(entry, src).items():
                    entry.set(key_name(entry, k), v)
                sides.add("worktree")
        if entry.is_dir and "worktree" in plan:
            remove_empty_dirs(repo.top / entry.rel, [repo.top / p for p in plan["worktree"][3]])
        if gone:
            what = {("index",): "unstaged", ("worktree",): "removed"}.get(
                tuple(sorted(gone)), "removed and unstaged")
            print(f"{entry.shown}: {paint(what, 'green')} (not in the "
                  f"{'index' if 'worktree' in gone and not args.staged else 'HEAD'} yet)")
            continue
        what = {("index",): "restored in the index", ("worktree",): "restored",
                ("index", "worktree"): "restored and staged"}.get(tuple(sorted(sides)))
        src = sources.get("worktree") or sources.get("index")
        name = entry.shown if entry.only is None else ", ".join(entry.only)
        if what:
            print(f"{name}: {paint(what, 'green')} ({entry.name} {src.synced})")
        else:
            print(f"{name}: nothing to restore")
    reg.finish(stage=False)
    write_staged(repo, staged_ops + unused_staged_sources(repo, unstaged_entries))
    return rc


def cmd_unlink(ctx, repo, args):
    reg = Registry(repo)
    for entry in select_entries(repo, reg, args.paths, whole=True):
        if args.dry_run:
            print(f"would unlink {entry.shown}")
            continue
        what, shown_rel = ("files" if entry.is_dir else "file"), entry.shown
        reg.remove_file(entry.rel)
        print(f"{paint('unlinked', 'green')} {shown_rel} ({what} kept)")
    if not args.dry_run:
        reg.finish()
    return EXIT_OK


def changed_paths(repo, rels):
    """Paths at or below these with uncommitted changes that rm would lose -
    untracked files too, not ignored ones; not a mere deletion (as git rm):
    its content is still in the index or HEAD. A git status per 100 of
    them."""
    result = set()
    for part in chunks(rels):
        p = repo.git(["status", "--porcelain", "-z", "--untracked-files=all", "--"]
                     + [lit(r) for r in part])
        skip = False
        for item in p.stdout.decode("utf-8", "replace").split("\0"):
            if skip or not item:
                skip = False
                continue
            if item[:2] not in (" D", "D "):
                result.add(item[3:])
            skip = item[0] in "RC"          # a rename: the old path follows
    return result


def cmd_rm(ctx, repo, args):
    """Like `git rm`: remove entries and their files, staged - of a
    directory, the files it has from its release; files of others there
    stay. Refused for all if one has uncommitted changes (also untracked
    files), unless -f; committed modifications don't count."""
    reg = Registry(repo)
    entries = select_entries(repo, reg, args.paths, whole=True)
    own = {}
    for entry in entries:
        problem = path_problem(entry.rel)
        if problem:
            raise FsError(f"{entry.shown}: {problem} - remove its entry with 'git assetsync "
                          f"unlink {shlex.quote(entry.rel)}'")
        try:
            own[entry.rel] = ensure_base(repo, reg, entry) if entry.is_dir else {entry.rel}
            ei = layer_entry(repo, entry, "index")
            if entry.is_dir and ei is not None and ei.blob and ei.blob != entry.blob:
                own[entry.rel] |= ensure_base(repo, ei.reg, ei)     # those the index has too
        except FsError as e:
            raise FsError(f"{entry.shown}: {e} - remove its entry with 'git assetsync unlink "
                          f"{path_arg(repo, entry.shown)}' and its files by hand")
    changed = changed_paths(repo, [e.rel for e in entries]) if not args.force else set()
    for entry in entries:
        if own[entry.rel] & changed:
            raise FsError(f"{entry.shown}: has uncommitted changes - use -f to remove it anyway")
    paths = sorted(set().union(*own.values())) if own and not args.dry_run else []
    if args.force:            # what pull gets again isn't lost
        keep_discarded(repo, find_discarded(repo, paths, paths, synced=layer_bases(repo, entries)))
    if paths:                 # all at once
        repo.git(["rm", "-q", "-f", "--ignore-unmatch", "--pathspec-from-file=-",
                  "--pathspec-file-nul"], data="\0".join(lit(p) for p in paths).encode("utf-8"))
        for path in paths:                  # untracked ones
            if (repo.top / path).is_file():
                (repo.top / path).unlink()
    for entry in entries:
        if args.dry_run:
            print(f"would remove {entry.shown}")
            continue
        paths = sorted(own[entry.rel])
        kept = ""
        if entry.is_dir:
            remove_empty_dirs(entry.target, [repo.top / path for path in paths])
            others = repo.dir_files(entry.rel) if entry.target.is_dir() else []
            kept = f" ({plural(len(others), 'other file')} kept)" if others else ""
            try:
                entry.target.rmdir()
            except OSError:
                pass
        shown_rel = entry.shown
        reg.remove_file(entry.rel)
        print(f"{paint('removed', 'green')} {shown_rel}{kept}")
    if not args.dry_run:
        reg.finish()
    return EXIT_OK


def cmd_mv(ctx, repo, args):
    reg = Registry(repo)
    old = repo.rel(repo.user_path(args.src))
    # an entry, or a directory with entries in it: all of them move (like git mv)
    moved = [old] if old in reg.files else sorted(r for r in reg.files if r.startswith(old + "/"))
    if not moved:
        raise FsError(f"'{old}' is not synced")
    dst = repo.user_path(args.dst)
    if args.dst.endswith(("/", "\\")) and not dst.is_dir():    # a directory, as git mv
        raise FsError(f"destination directory does not exist, source={old}, "
                      f"destination={args.dst}")
    if dst.is_dir():
        dst = dst / Path(old).name
    new = repo.rel(dst)
    problem = path_problem(new)
    if problem:
        raise FsError(f"cannot move to '{new}': {problem}")
    if new == old or new.startswith(old + "/"):
        raise FsError(f"cannot move '{old}' into itself")
    if new in reg.files or dst.exists():
        raise FsError(f"'{new}' already exists")
    if not dst.parent.is_dir():       # as git mv
        raise FsError(f"destination directory does not exist, source={old}, destination={new}")
    renames = {r: new + r[len(old):] for r in moved}
    others = sorted({o for r in moved for o in reg.overlapping(renames[r]) if o not in renames})
    if others:
        raise FsError(f"cannot move to '{new}': overlaps with the entry for {', '.join(others)}")
    count = "" if moved == [old] else f" ({len(moved)} entries)"
    if args.dry_run:
        print(f"would move {old} -> {new}{count}")
        return EXIT_OK
    # a directory entry moves as a whole, files of others in it along
    along = ""
    entry = Entry(reg, old) if moved == [old] else None
    if entry and entry.is_dir:
        own = base_paths(repo, entry)
        others = [p for p in repo.dir_files(old) if own is not None and p not in own]
        along = f"; {plural(len(others), 'other file')} moved along" if others else ""
    if repo.git(["ls-files", "--error-unmatch", "--", lit(old)], check=False).returncode == 0:
        repo.git(["mv", "--", old, new])      # takes paths literally
    elif (repo.top / old).exists():
        (repo.top / old).rename(dst)
    for r in moved:
        reg.rename_file(r, renames[r])
    reg.finish()
    kept = f"{len(moved)} entries kept" if count else "entry kept"
    print(f"{paint('moved', 'green')} {old} -> {new} ({kept}{along})")
    return EXIT_OK


def source_text(s, name, reg):
    """'URL (type, N files)' for source -v."""
    return (f"{s.get('url', '')} (" + (f"type {s['type']}, " if s.get("type") else "")
            + f"{plural(len(reg.source_files(name)), 'file')})")


def source_command(name, s):
    """The source set command that gives [source] name as it is."""
    return shlex.join(["git", "assetsync", "source", "set", name, "--url", s.get("url", "")]
                      + (["--type", s["type"]] if s.get("type") else ["--no-type"]))


def cmd_source(ctx, repo, args):
    """List, rename and change the [source]s. Only .git-assetsync is
    changed (and staged); `pull` then updates and stages the files.
    source set without options: the source set command that gives it."""
    reg = Registry(repo)
    action = args.action
    if not action:
        for name, s in sorted(reg.sources.items()):
            print(f"{name}\t{source_text(s, name, reg)}" if args.verbose else name)
        return EXIT_OK
    change = action == "rename" or changes(args)
    if action == "set" and args.list:
        if args.name or change:
            raise FsError("--list takes no NAME and no options")
        for name, s in sorted(reg.sources.items()):
            print(source_command(name, s))
        return EXIT_OK
    if not args.name:
        raise FsError("give the source to change or show (NAME), or --list for all")
    if args.name not in reg.sources:
        raise FsError(f"no source '{args.name}' in {REGISTRY}"
                      + (f" (known: {', '.join(sorted(reg.sources))})" if reg.sources else ""))
    s = reg.sources[args.name]
    if not change:
        print(source_command(args.name, s))
        return EXIT_OK
    reg.dry_run = args.dry_run
    would = "would: " if args.dry_run else ""
    done = []
    if action == "rename":
        new = args.value
        if not new or "\n" in new:
            raise FsError("invalid source name")
        if new in reg.sources:
            raise FsError(f"source '{new}' already exists")
        reg.rename_source(args.name, new)
        reg.finish(stage=not args.worktree)
        print(f"would rename {args.name} -> {new}" if args.dry_run else
              f"{paint(f'renamed {args.name} -> {new}', 'green')}; {REGISTRY} {registry_done(not args.worktree)}")
        return EXIT_OK
    if args.url:
        url = source_url(args.url)
        other = reg.find_source(url, exclude=args.name)
        if other:
            raise FsError(f"source '{other}' already has this URL - move the files to it with "
                          f"'git assetsync set <file>... --source {other}'")
        if norm_url(url) != norm_url(s.get("url", "")):
            done.append(f"source {args.name}: url {s.get('url', '')} -> {url}")
            reg.set_source(args.name, "url", url)
    if args.type or args.no_type:
        derived = "(derived from the host)"
        if (s.get("type") or None) != args.type:
            done.append(f"source {args.name}: type {s.get('type') or derived} -> "
                        f"{args.type or derived}")
            reg.set_source(args.name, "type", args.type)
    if not done:
        print("nothing to change")
        return EXIT_OK
    for line in done:
        print(f"{would}{paint(line, 'green')}")
    if not args.dry_run:
        reg.finish(stage=not args.worktree)
        print(pending_note(bool(reg.source_files(args.name)), not args.worktree))
    return EXIT_OK


def filter_command(name, steps):
    """The filter set command that gives the filter name with its steps:
    each step as its option."""
    return " ".join([shlex.join(["git", "assetsync", "filter", "set", name])]
                    + [shlex.join(["--" + w[0]] + w[1:]) for w in map(shlex.split, steps)])


def cmd_filter(ctx, repo, args):
    """List, show and change the named filters [filter "NAME"]. Only
    .git-assetsync is changed (and staged); entries using a changed filter
    then show as pending, and pull applies it."""
    reg = Registry(repo)
    action = args.action
    if not action:
        for name, steps in sorted(reg.filters.items()):
            users = reg.filter_users(name)
            print(f"{name}\t({plural(len(steps), 'step')}; "
                  + (f"used by {and_list(users)}" if users else "not used") + ")")
        if not reg.filters:
            print(f"no filters in {REGISTRY}")
        return EXIT_OK
    if action == "set" and args.list:
        if args.name or changes(args):
            raise FsError("--list takes no NAME and no options")
        for name, steps in sorted(reg.filters.items()):
            print(filter_command(name, steps))
        return EXIT_OK
    if not args.name:
        raise FsError("give the filter to change or show (NAME), or --list for all")
    if action == "add" and args.name in reg.filters:
        raise FsError(f"filter '{args.name}' already exists (change it with 'git assetsync "
                      f"filter set {args.name} ...')")
    if action != "add" and args.name not in reg.filters:
        raise FsError(f"no filter '{args.name}' in {REGISTRY}"
                      + (f" (known: {', '.join(sorted(reg.filters))})" if reg.filters else ""))
    users = reg.filter_users(args.name) if args.name in reg.filters else []
    if action == "test":
        return filter_test(ctx, repo, reg, args)
    if action == "show":
        for step in reg.filters[args.name]:
            print(step)
        print(f"({'used by ' + and_list(users) if users else 'not used'})")
        return EXIT_OK
    reg.dry_run = args.dry_run
    would = None              # rename, remove: their own words for -n
    if action in ("add", "set"):
        steps = filter_steps(args)
        if not steps and action == "set":
            print(filter_command(args.name, reg.filters[args.name]))
            return EXIT_OK
        if action == "add" and not re.fullmatch(r"[\w.+-]+", args.name):     # a new name
            raise FsError(f"invalid filter name '{args.name}' (letters, digits, '.', '+', '-', "
                          "'_')")
        if not steps:
            raise FsError("give the steps of the filter (--extract, --include, --move, ...)")
        expand_steps(steps, dict(reg.filters, **{args.name: steps}), (args.name,))
        if action == "set" and [shlex.split(x) for x in steps] == \
                [shlex.split(x) for x in reg.filters[args.name]]:
            print("nothing to change")
            return EXIT_OK
        reg.set_filter(args.name, steps)
        done = f"filter {args.name}: {', '.join(steps)}" + (" (new)" if action == "add" else "")
    elif action == "rename":
        if not re.fullmatch(r"[\w.+-]+", args.value):
            raise FsError(f"invalid filter name '{args.value}'")
        if args.value in reg.filters:
            raise FsError(f"filter '{args.value}' already exists")
        reg.rename_filter(args.name, args.value)
        done = f"renamed filter {args.name} -> {args.value}"
        would = f"would rename filter {args.name} -> {args.value}"
    else:   # remove
        if users:
            raise FsError(f"filter '{args.name}' is used by {and_list(users)}")
        reg.remove_filter(args.name)
        done = f"removed filter {args.name}"
        would = f"would remove filter {args.name}"
    if action == "set" and users:
        done += f" (used by {and_list(users)})"
    if args.dry_run:      # a change of the steps as set shows one, else as git
        print(would or f"would: {done}")
    elif action == "set" and users:
        reg.finish(stage=not args.worktree)
        print(paint(done, "green"))
        print(pending_note(True, not args.worktree))
    else:
        reg.finish(stage=not args.worktree)
        print(f"{paint(done, 'green')}; {REGISTRY} {registry_done(not args.worktree)}")
    return EXIT_OK


def filter_test(ctx, repo, reg, args):
    """Apply a filter to local files (as if they were the assets) or to the
    assets of a release, and list the result or write it to a directory -
    without changing anything in the repository."""
    if bool(args.files) == bool(args.source):
        raise FsError("give the input: FILE... (local files, as if they were the assets) "
                      "or --source SOURCE (the assets of its release)")
    out_dir = repo.user_path(args.output) if args.output else None
    if out_dir and (out_dir.is_file() or out_dir.is_dir() and any(out_dir.iterdir())):
        raise FsError(f"'{args.output}' is not an empty directory")
    what = f"filter {args.name}"
    trusted = ensure_trusted(repo, named_steps(args.name), reg.filters)
    with Work(what, repo.top, {}, trusted) as work:
        files = {}
        if args.source:
            url, spec, _ = given_source(reg, args)
            check_sourcecode(url, spec.get("type"), args.sourcecode)
            origin, release = ctx.release(url, spec)
            assets = entry_assets(origin, release, asset_option(args), args.sourcecode,
                                  given_patterns(args.exclude_asset, "--exclude-asset"))
            for a in assets:
                add_member(files, safe_path(a.name, f"{what}: asset"),
                           (get_asset(origin, release, a)[0], False), what)
            print(paint(f"input: {origin.label} {release.tag}: "
                        f"{', '.join(a.name for a in assets)}", "dim", "err"), file=sys.stderr)
        for name in args.files or []:
            path = repo.user_path(name)
            if path.is_dir():
                for p in sorted(path.rglob("*")):
                    if p.is_file():
                        rel = safe_path(p.relative_to(path).as_posix(), what)
                        add_member(files, rel, (p, exec_bit(p.stat())), what)
            elif path.is_file():
                add_member(files, safe_path(path.name, what), (path, False), what)
            else:
                raise FsError(f"'{name}' not found")
        steps = reg.filters[args.name]
        width = max(len(s) for s in steps) if steps else 0

        def report(step, text):
            print(paint(f"{step:<{min(width, 40)}}  {text}", "dim", "err"), file=sys.stderr)
        result = checked_result(run_steps(files, steps, work, reg.filters, (args.name,),
                                          report), what)
        if out_dir:
            materialize(result, out_dir)
            print(f"{paint(plural(len(result), 'file'), 'green')} written to {args.output}")
            return EXIT_OK
        width = max(len(human_size(src.stat().st_size)) for src, _ in result.values())
        for rel, (src, executable) in sorted(result.items()):
            print(f"{human_size(src.stat().st_size):>{width}}  {rel}"
                  + ("  (executable)" if executable else ""))
    return EXIT_OK


def cmd_trust(ctx, repo, args):
    """Filters run commands only if trusted - in this repository's own
    config, never committed: whoever can change .git-assetsync could
    otherwise run commands on every machine that pulls. A trust is for a
    filter as it is: changing it, or a script it runs, needs a new one."""
    reg = Registry(repo)
    commands = [n for n in sorted(reg.filters) if runs_commands(reg.filters[n])]
    for name in args.names:
        if name not in reg.filters:
            raise FsError(f"no filter '{name}' in {REGISTRY}")
    if args.revoke:
        if not args.names:
            raise FsError("give the filters to no longer trust")
        for name in args.names:
            set_trust(repo, name, reg.filters, trust=False)
            print(f"filter {name}: {paint('no longer trusted', 'yellow')}")
        return EXIT_OK
    names = args.names or (commands if args.all else [])
    for name in names:
        if not runs_commands(reg.filters[name]):
            print(f"filter {name} runs no commands - nothing to trust")
            continue
        set_trust(repo, name, reg.filters)
        print(f"filter {name}: {paint('trusted', 'green')}")
    if names or args.all:
        return EXIT_OK
    if not commands:
        print("no filter runs commands")
        return EXIT_OK
    names_trusted = {v.partition(" ")[2] for v in trusted_values()}
    missing = []
    for name in commands:
        if is_trusted(repo, name, reg.filters):
            state = paint("trusted", "green")
        else:
            missing.append(name)
            state = paint("changed since trusted" if name in names_trusted else "not trusted",
                          "yellow")
        users = reg.filter_users(name)
        print(f"filter {name}: {state}" + (f" (used by {and_list(users)})" if users else ""))
        show_commands(name, reg.filters, repo)
    if missing and sys.stdin.isatty() and sys.stdout.isatty():
        for name in missing:
            if ask(f"Trust filter {name}? [y/N] "):
                set_trust(repo, name, reg.filters)
                print(f"filter {name}: {paint('trusted', 'green')}")
    elif missing:
        print(f'  (use "git assetsync filter trust <name>..." or "git assetsync filter trust --all" to trust '
              'them in this repository)')
    return EXIT_OK


def hook_dir(repo, action=None):
    """(directory of the hooks, set by core.hooksPath); a warning for that
    with action (e.g. 'installing into')."""
    hp = config_get("core.hooksPath")
    if hp:
        hookdir = Path(os.path.expanduser(hp))
        if not hookdir.is_absolute():
            hookdir = repo.top / hookdir
        if action:
            warn(f"core.hooksPath is set; {action} {hookdir} "
                 "(may affect other repositories using it)")
    else:
        hookdir = Path(out(repo.git(["rev-parse", "--git-path", "hooks"])))
        if not hookdir.is_absolute():
            hookdir = repo.top / hookdir
    return hookdir, bool(hp)


def hook_snippet(name):
    comment, cmd = HOOKS[name]
    return f"# {HOOK_MARKER}: {comment}\n{cmd}\n"


def is_our_hook_line(line):
    s = line.strip()
    return s.startswith((f"# {HOOK_MARKER}:", "git assetsync hook ")) or \
        "git_assetsync_refs" in s


def only_ours(lines):
    """A hook file with nothing but our lines (and what we wrote around them)."""
    return all(is_our_hook_line(ln) or ln.strip() in ("", "#!/bin/sh") for ln in lines)


def hook_plan(name, text):
    """(state, text to write) of the hook name with the text it has now (None:
    no hook): 'new', 'installed' (as it would be written), 'outdated' (our
    lines of an older version), 'other' (a hook of another tool, without our
    lines: then the text with them added right after the #! line)."""
    snippet = hook_snippet(name)
    # no 'exit 0' at the end: lines others add (e.g. git lfs) are appended
    fresh = "#!/bin/sh\n" + snippet
    if text is None:
        return "new", fresh
    lines = text.splitlines(keepends=True)
    at = next((i for i, ln in enumerate(lines) if is_our_hook_line(ln)), None)
    if at is None:
        # right after the shebang: before commands that read the pushed refs
        # from stdin (git lfs pre-push), or an exec/exit at the end
        at = 1 if lines and lines[0].startswith("#!") else 0
        return "other", "".join(lines[:at] + [snippet] + lines[at:])
    # ours: our lines replaced with the current ones, in the same place
    rest = [ln for ln in lines if not is_our_hook_line(ln)]
    new = fresh if only_ours(lines) else "".join(rest[:at] + [snippet] + rest[at:])
    return ("installed" if new == text else "outdated"), new


def cmd_hooks(repo, args):
    """hooks: the state of each hook; hooks install / uninstall."""
    if args.action == "install":
        return hooks_install(repo, args)
    if args.action == "uninstall":
        return hooks_uninstall(repo, args)
    hookdir, by_config = hook_dir(repo)
    if by_config:
        print(f"hooks directory: {hookdir} (core.hooksPath)")
    for name in HOOKS:
        f = hookdir / name
        state, _ = hook_plan(name, f.read_bytes().decode("utf-8", "replace")
                             if f.is_file() else None)
        print(f"{name}: " + {
            "installed": paint("installed", "green"),
            "outdated": paint("outdated", "yellow")
            + " (update with 'git assetsync hooks install')",
            "new": paint("not installed", "dim")
            + " (install with 'git assetsync hooks install')",
            "other": paint("hook of another tool, without our lines", "yellow")
            + " (add them with 'git assetsync hooks install --force')"}[state])
    for name in OLD_HOOKS:
        if our_hook_lines(hookdir / name):
            print(f"{name}: {paint('outdated', 'yellow')} "
                  "(remove with 'git assetsync hooks install')")
    return EXIT_OK


def our_hook_lines(f):
    """The lines of the hook file f (None: none of ours in it)."""
    if not f.is_file():
        return None
    lines = f.read_bytes().decode("utf-8", "replace").splitlines(keepends=True)
    return lines if any(is_our_hook_line(ln) for ln in lines) else None


def remove_our_lines(f, name, lines, note=""):
    """Remove our lines from the hook file f: the file if nothing else is in it."""
    if only_ours(lines):
        f.unlink()
        print(f"{name}: {paint('removed', 'green')}{note}")
    else:
        f.write_bytes("".join(ln for ln in lines if not is_our_hook_line(ln)).encode("utf-8"))
        print(f"{name}: {paint('git-assetsync lines removed', 'green')}{note}, rest of hook kept")


def remove_old_hooks(hookdir):
    """Our lines in hooks of older versions (OLD_HOOKS) removed."""
    for name in OLD_HOOKS:
        lines = our_hook_lines(hookdir / name)
        if lines:
            remove_our_lines(hookdir / name, name, lines, " (no longer used)")


def hooks_install(repo, args):
    hookdir, _ = hook_dir(repo, "installing into")
    hookdir.mkdir(parents=True, exist_ok=True)
    for name in HOOKS:
        f = hookdir / name
        state, new = hook_plan(name, f.read_bytes().decode("utf-8", "replace")
                               if f.exists() else None)
        if state == "other" and not args.force:
            where = (" (first: commands after them that read the pushed refs, like git lfs "
                     "pre-push, still get them)" if name == "pre-push" else "")
            print(f"{name}: {paint('hook exists', 'yellow')}, add these lines to "
                  f"{f}{where}:\n{hook_snippet(name)}"
                  "(or run 'git assetsync hooks install --force' to add them)")
            continue
        if state == "installed":
            print(f"{name}: already installed")
            continue
        f.write_bytes(new.encode("utf-8"))
        if state == "new":
            f.chmod(0o755)
        print(f"{name}: " + paint({"new": "installed", "outdated": "updated",
                                   "other": "lines added to the existing hook"}[state], "green"))
    remove_old_hooks(hookdir)
    return EXIT_OK


def hooks_uninstall(repo, args):
    """Remove our hooks. A hook file that only contains our snippet is deleted;
    in other hook files only our lines are removed, the rest stays untouched."""
    hookdir, _ = hook_dir(repo, "removing from")
    for name in HOOKS:
        f = hookdir / name
        if not f.is_file():
            print(f"{name}: {paint('not installed', 'dim')}")
            continue
        lines = our_hook_lines(f)
        if lines:
            remove_our_lines(f, name, lines)
        else:
            print(f"{name}: {paint('not installed', 'dim')} (existing hook left unchanged)")
    remove_old_hooks(hookdir)
    return EXIT_OK


# --------------------------------------------------------------------------

BASIC_COMMANDS = ("status", "pull", "diff", "difftool", "restore", "add", "rm", "unlink", "mv")


def command_list(sub, t):
    """--help: the commands with their summaries, basic ones first (the
    rest in the order they were defined; not the hidden `hook`), in the colors of the
    theme t of argparse (headings, and names like its positionals). As in
    git-filesync."""
    width = max(shutil.get_terminal_size().columns - 2, 40)
    helps = {a.dest: a.help for a in sub._choices_actions if a.help != argparse.SUPPRESS}

    def group(title, names):
        lines = [f"{t.heading}{title}:{t.reset}"]
        for n in names:
            text = textwrap.wrap(helps[n], width, initial_indent=" " * 20,
                                 subsequent_indent=" " * 20)
            text[0] = f"  {t.action}{n}{t.reset}{' ' * (18 - len(n))}" + text[0][20:]
            lines += text
        return "\n".join(lines)
    advanced = [n for n in helps if n not in BASIC_COMMANDS]
    return group("basic commands", BASIC_COMMANDS) + "\n\n" + group("advanced commands", advanced)


THEME_KEYS = ("usage", "prog", "summary_short_option", "summary_long_option", "summary_action",
              "heading", "action", "reset")


class Parser(argparse.ArgumentParser):
    """A command's parser: argparse shows an optional value as '--color
    [WHEN]', but it is taken only as --color=WHEN, like git (see run) -
    the usage and the help say so. As in git-filesync."""
    def format_usage(self):
        return equals_value(super().format_usage())

    def format_help(self):
        return equals_value(super().format_help())


def equals_value(text):
    """'--color [WHEN]' -> '--color[=WHEN]', also with argparse's colors."""
    esc = r"((?:\x1b\[[0-9;]*m)*)"
    return re.sub(rf"--color{esc} {esc}\[{esc}WHEN{esc}\]", r"--color\1\2[=\3WHEN\4]", text)


class MainParser(argparse.ArgumentParser):
    """The parser of git assetsync itself: its usage line and the grouped
    command list in the colors argparse uses for the rest of the help
    (Python 3.14 and later; before, none). As in git-filesync."""
    commands: Any = None      # the action of the commands (add_subparsers)

    def theme(self):
        t = getattr(self._get_formatter(), "_theme", None)
        return t or SimpleNamespace(**dict.fromkeys(THEME_KEYS, ""))

    def format_usage(self):
        t = self.theme()
        return (f"{t.usage}usage: {t.reset}{t.prog}{self.prog}{t.reset} "
                f"[{t.summary_short_option}-h{t.reset}] [{t.summary_long_option}--version"
                f"{t.reset}] {t.summary_action}<command>{t.reset} ...\n")

    def format_help(self):
        return (self.format_usage() + "\n" + super().format_help() + "\n"
                + command_list(self.commands, self.theme())
                + "\n\nWithout a command: status. 'git assetsync <command> -h' describes a "
                  "command\nand lists its options.\n")


def describe_commands(parser):
    """Let each command's -h start with its line from the command list (as
    a sentence), also for the actions of source, filter and cache."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for choice in action._choices_actions:
                p = action.choices[choice.dest]
                if p.description is None and choice.help:
                    p.description = choice.help[0].upper() + choice.help[1:] + "."
                describe_commands(p)


class PipeGuard:
    """sys.stdout / sys.stderr: once the reader is gone (output piped into
    e.g. `head`, which exited early), the rest goes to the null device. A
    command that only looks then stops (stop); one that changes something
    finishes its work - never half of it - and main() returns EXIT_PIPE."""
    broken = False
    stop = False

    def __init__(self, stream, each=False):
        self._stream, self._each = stream, each   # each: flushed at once (stderr)

    def __getattr__(self, name):
        return getattr(self._stream, name)

    def _gone(self, e):
        # Windows reports a closed pipe as EINVAL
        if not isinstance(e, BrokenPipeError) and getattr(e, "errno", None) != 22:
            raise e
        PipeGuard.broken = True
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), self._stream.fileno())
        except (OSError, ValueError):
            pass
        if PipeGuard.stop:
            raise BrokenPipeError()

    def write(self, text):
        try:
            n = self._stream.write(text)
            if self._each:        # as from Python 3.9 on, also in 3.8
                self._stream.flush()
            return n
        except OSError as e:
            self._gone(e)
            return len(text)

    def flush(self):
        try:
            self._stream.flush()
        except OSError as e:
            self._gone(e)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        # LF line ends like git's output, also on Windows (no CRLF translation);
        # not for streams replaced by something else (no reconfigure)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="replace", newline="\n")
    sys.stdout, sys.stderr = PipeGuard(sys.stdout), PipeGuard(sys.stderr, each=True)
    try:
        rc = run(argv)
        sys.stdout.flush()
        sys.stderr.flush()
    except BrokenPipeError:   # a command that only looks: stopped
        rc = EXIT_PIPE
    return EXIT_PIPE if PipeGuard.broken and rc == EXIT_OK else rc


def count(text):
    """argparse type: a whole number from 0 on (--max-count 0: none, as git)."""
    try:
        n = int(text)
    except ValueError:
        n = -1
    if n < 0:
        raise argparse.ArgumentTypeError(f"not a number from 0 on: '{text}'")
    return n


def only_looks(args):
    """Does the command only look (show, list, check) - change nothing?"""
    action = getattr(args, "action", None)
    return args.cmd in ("status", "diff", "difftool", "verify", "releases") or \
        action is None and args.cmd in ("source", "filter", "cache", "hooks") or \
        action in ("releases", "show", "list", "dir") or \
        action == "map" and not args.dir and not args.unset or \
        action == "test" and not args.output or \
        action == "trust" and not (args.names or args.all or args.revoke) or \
        getattr(args, "dry_run", False) or shows(args)


def changes(args):
    """Does set, source set or filter set get something to change - else it
    shows (see set_command(), source_command(), filter_command())?"""
    if args.cmd == "set":
        return bool(args.source or args.type or args.release is not None or args.latest or
                    args.prerelease is not None or args.asset is not None or
                    args.no_asset or args.exclude_asset is not None or args.no_exclude_asset or
                    args.sourcecode or args.no_sourcecode or args.filter or
                    args.no_filter)
    if args.cmd == "source":
        return bool(args.url or args.type or args.no_type)
    return bool(getattr(args, "steps", None))


def shows(args):
    """set, source set, filter set showing (also --list)."""
    return (args.cmd == "set" or getattr(args, "action", None) == "set"
            and args.cmd in ("source", "filter")) and not changes(args)


def run(argv):
    # the parents of the commands: Parser like the commands (typing of parents)
    colorp = Parser(add_help=False)
    colorp.add_argument("--color", nargs="?", const="always", default="auto", metavar="WHEN",
                        choices=["always", "never", "auto"],
                        help="colored output: always, never or auto (default)")
    remotep = Parser(add_help=False)
    remotep.add_argument("--remote", action="store_true",
                         help="ignore mappings (source map) this once, use the upstream URL")
    worktreep = Parser(add_help=False)
    worktreep.add_argument("-W", "--worktree", action="store_true",
                           help=f"change {REGISTRY} in the working tree only, nothing staged")

    def releases_options(parser, assets):     # releases, source releases
        parser.add_argument("-v", "--verbose", action="store_true",
                            help="also the description of each release, in full")
        parser.add_argument("--assets", action="store_true", help=assets)
        g = parser.add_mutually_exclusive_group()
        g.add_argument("--max-count", type=count, default=10, metavar="N",
                       help="the newest N releases (default: 10; 0: none, as in git log)")
        g.add_argument("--all", action="store_true", help="all releases")
    colorp.add_argument("--no-color", dest="color", action="store_const", const="never",
                        help="same as --color=never")

    argv = list(sys.argv[1:] if argv is None else argv)
    # like git: --color takes a value only as --color=WHEN; alone it is
    # always, and what follows is no value of it (releases --color a.bin)
    end = argv.index("--") if "--" in argv else len(argv)
    argv = [a if a != "--color" else "--color=always" for a in argv[:end]] + argv[end:]
    # the help in colors (argparse: Python 3.14 and later) when the output would be
    color = {}
    import inspect
    if "color" in inspect.signature(argparse.ArgumentParser).parameters:
        opts = argv[:argv.index("--")] if "--" in argv else argv
        color["color"] = ("-h" in opts or "--help" in opts) and \
            color_wanted(color_mode(argv), sys.stdout)
    ap = MainParser(prog="git assetsync", usage=argparse.SUPPRESS,
                    description="Keep files in sync with release assets of other projects.",
                    **color)
    ap.add_argument("--version", action="version", version=f"git-assetsync {__version__}")
    # prog: usage=SUPPRESS would leave the commands' prefix empty; parser_class:
    # not MainParser for them (their actions take it over)
    sub = ap.add_subparsers(dest="cmd", metavar="<command>", prog="git assetsync",
                            parser_class=Parser)
    ap.commands = sub

    p = sub.add_parser("status", parents=[colorp, remotep], help="show the state of the synced files")
    p.add_argument("paths", nargs="*", metavar="PATH", help="files or directories (default: all)")
    p.add_argument("-s", "--short", action="store_true",
                   help="short format: upstream, index and working tree columns")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="also list all files with their sources")
    p.add_argument("--exit-code", action="store_true",
                   help="exit with 1 if something is to pull or a file is modified")
    p.add_argument("--no-fetch", action="store_true",
                   help="don't ask the platform for new releases")

    p = sub.add_parser("pull", parents=[colorp, remotep], help="update files to the selected release")
    p.add_argument("paths", nargs="*", metavar="PATH", help="files or directories")
    p.add_argument("--all", action="store_true", help="all files with something to pull")
    p.add_argument("--release", metavar="TAG|PATTERN",
                   help="this release instead of the one the entry selects (a pattern: the "
                        "newest matching), once - the selection stays as it is")
    p.add_argument("--overwrite", action="store_true", help="discard local modifications")
    p.add_argument("-W", "--worktree", action="store_true",
                   help="files and entry in the working tree only, nothing staged (to try a "
                        "newer version)")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="first name where each entry comes from (as status -v)")
    p.add_argument("-n", "--dry-run", action="store_true",
                   help="only report what would happen")

    for name, hlp, desc in (
            ("diff", "show local modifications against what the release gave", None),
            ("difftool", "same in the configured difftool",
             "Show local modifications against what the release gave in the configured "
             "difftool.")):
        p = sub.add_parser(name, parents=[colorp, remotep], help=hlp, description=desc,
                           epilog="Options after '--' are passed to git " + name + ".")
        p.add_argument("paths", nargs="*", metavar="PATH",
                       help="files or directories (default: all)")
        p.add_argument("--upstream", action="store_true",
                       help="instead of the local modifications: what 'pull' would bring "
                            "(synced -> selected release)")
        p.add_argument("--release", metavar="TAG|PATTERN",
                       help="with --upstream: what 'pull --release' would bring")
        p.add_argument("--cached", "--staged", dest="cached", action="store_true",
                       help="the index instead of the working tree (against the base of "
                            "the entry the index has)")
        if name == "difftool":
            p.add_argument("-d", "--dir-diff", action="store_true",
                           help="compare all files at once, as two directories")
            p.add_argument("-y", "--no-prompt", dest="prompt", action="store_const",
                           const=False, help="don't ask before launching the tool for "
                                             "each file")
            p.add_argument("--prompt", dest="prompt", action="store_const", const=True,
                           help="ask before each file (the default, unless difftool.prompt "
                                "= false); the last of -y and --prompt counts")
        else:
            p.add_argument("--exit-code", action="store_true",
                           help="exit with 1 if there are differences, like git diff")
            p.add_argument("--quiet", action="store_true",
                           help="show nothing; exit with 1 if there are differences")

    filterp = Parser(add_help=False)
    g = filterp.add_argument_group("filter steps (applied in the order given)")
    g.add_argument("--extract", action=StepOption, nargs="*", metavar="PATTERN",
                   help="unpack the matching files (default: all), which must be archives "
                        "(zip, tar, tar.gz/bz2/xz; .gz/.bz2/.xz files; 7z with 7-Zip)")
    g.add_argument("--subdir", action=StepOption, metavar="PATH",
                   help="only the files below PATH, as the root")
    g.add_argument("--strip", action=StepOption, type=int, metavar="N",
                   help="remove N leading directories from the paths")
    g.add_argument("--include", action=StepOption, nargs="+", metavar="PATTERN",
                   help="only the files matching any of the patterns (gitignore-like)")
    g.add_argument("--exclude", action=StepOption, nargs="+", metavar="PATTERN",
                   help="not the files matching any of the patterns")
    g.add_argument("--move", action=StepOption, nargs=2, metavar=("PATTERN", "TARGET"),
                   help="move what matches - a file, or a directory with all below it: "
                        "into TARGET/ (with a trailing '/') under its name, or to the path "
                        "TARGET with {path} {dir} {parent} {name} {stem} {ext}")
    g.add_argument("--copy", action=StepOption, nargs=2, metavar=("PATTERN", "TARGET"),
                   help="copy the matching files to TARGET, as --move does, keeping them where they are")
    g.add_argument("--apply", action=StepOption, nargs=2, metavar=("PATTERN", "NAME"),
                   help="apply the filter NAME to the matching files")
    g.add_argument("--executable", action=StepOption, nargs="+", metavar="PATTERN",
                   help="make the matching files executable (an asset itself never is)")
    g.add_argument("--eol", action=StepOption, nargs=2, metavar=("PATTERN", "lf|crlf|native"),
                   help="line endings of the matching text files (binary ones stay, as for "
                        "git's text=auto); native: CRLF on Windows, else LF")
    g.add_argument("--changelog", action=StepOption, nargs="+", metavar="PATTERN",
                   help="add the text of the matching files to the release notes in pull's "
                        "commit message (the files stay)")
    g.add_argument("--convert", action=StepOption, nargs=3,
                   metavar=("PATTERN", "TARGET", "COMMAND"),
                   help="convert each matching file with COMMAND (run by sh): {in} the file, "
                        "{out} the result, which replaces it at TARGET (placeholders as for "
                        "--move; TARGET/: {out} is a directory); {root}: the repository")
    g.add_argument("--run", action=StepOption, nargs=2, metavar=("PATTERN", "COMMAND"),
                   help="run COMMAND on the matching files ('*': all) at once: {in} a "
                        "directory with them, {out} an empty directory for the result, which "
                        "replaces them")

    p = sub.add_parser("restore", parents=[colorp],
                       help="discard changes: back to the layer below (index, HEAD), without "
                            "pulling")
    p.add_argument("paths", nargs="+", metavar="PATH", help="files or directories")
    p.add_argument("-S", "--staged", action="store_true",
                   help="restore the index (from HEAD) instead of the working tree (from "
                        "the index)")
    p.add_argument("-W", "--worktree", action="store_true",
                   help="restore the working tree (the default; with -S: both, from HEAD)")

    p = sub.add_parser("add", parents=[colorp, remotep],
                       help="take a file or directory from release assets")
    p.add_argument("--filter", metavar="NAME",
                   help="the named filter (see 'filter add') to apply to the assets")
    p.add_argument("source", metavar="SOURCE",
                   help=f"name of a [source] in {REGISTRY}, or URL (owner/repo: github.com)")
    p.add_argument("path", metavar="PATH",
                   help="file in this repository; with a trailing '/' or an existing "
                        "directory: a directory for the files of the release (files of "
                        "others there stay)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--asset", metavar="PATTERN", action="append",
                   help="the assets of the release to take: those matching the glob pattern "
                        "(repeat for more; default: '*', all)")
    g.add_argument("--no-asset", action="store_true",
                   help="no uploaded assets: only the source code archive (--sourcecode)")
    p.add_argument("--exclude-asset", metavar="PATTERN", action="append",
                   help="but not the assets matching the glob pattern (repeat for more)")
    p.add_argument("--sourcecode", metavar="FORMAT",
                   help="the release's source code archive too (zip, tar.gz; GitLab also "
                        "tar.bz2, tar)")
    p.add_argument("--release", metavar="TAG|PATTERN",
                   help="release to take: an exact tag (pinned) or the newest matching "
                        "(default: the latest release)")
    p.add_argument("--prerelease", action="store_true", help="prereleases count too")
    p.add_argument("--type", choices=sorted(PLATFORMS), metavar="|".join(sorted(PLATFORMS)),
                   help="platform of the URL's host (default: derived from it)")
    p.add_argument("--force", action="store_true",
                   help="replace an existing entry")
    p.add_argument("--overwrite", action="store_true",
                   help="replace an existing file (directory content) with what the release "
                        "gives")
    p.add_argument("-W", "--worktree", action="store_true",
                   help="file (directory) and entry in the working tree only, nothing staged")
    p.add_argument("-n", "--dry-run", action="store_true", help="only show what would be done")

    p = sub.add_parser("set", parents=[colorp, worktreep],
                       help="change entries: source, release selection, asset or filter",
                       description="Change entries: source, release selection, asset or "
                                   "filter. Without options: show each entry as the set "
                                   "command that gives it.")
    p.add_argument("paths", nargs="*", metavar="PATH", help="files or directories")
    p.add_argument("--list", action="store_true",
                   help="show all entries as set commands, one per line")
    p.add_argument("--source", metavar="URL|SOURCE",
                   help="take the files from another source (URL or name, as for add)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--release", metavar="TAG|PATTERN",
                   help="release to take: a tag pins, a pattern takes the newest matching")
    g.add_argument("--latest", action="store_true", help="follow the latest release")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--prerelease", dest="prerelease", action="store_true", default=None,
                   help="prereleases count too")
    g.add_argument("--no-prerelease", dest="prerelease", action="store_false",
                   help="prereleases don't count")
    p.add_argument("--type", choices=sorted(PLATFORMS), metavar="|".join(sorted(PLATFORMS)),
                   help="with --source, a new one: platform of its host")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--asset", metavar="PATTERN", action="append",
                   help="the assets matching the glob pattern (repeat for more; '*': all)")
    g.add_argument("--no-asset", action="store_true",
                   help="no uploaded assets: only the source code archive")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--exclude-asset", metavar="PATTERN", action="append",
                   help="but not the assets matching the pattern (repeat for more)")
    g.add_argument("--no-exclude-asset", action="store_true", help="exclude no assets")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--sourcecode", metavar="FORMAT",
                   help="the release's source code archive in FORMAT (zip, tar.gz, ...)")
    g.add_argument("--no-sourcecode", action="store_true", help="no source code archive")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--filter", metavar="NAME", help="use the named filter NAME")
    g.add_argument("--no-filter", action="store_true", help="use no filter")
    p.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")

    p = sub.add_parser("releases", parents=[colorp, remotep],
                       help="list the releases entries may take (and their assets)",
                       description="List per entry the releases its release selection lets it "
                                   "take, newest first (and the assets it takes).")
    releases_options(p, "also list the assets the entry takes")
    p.add_argument("paths", nargs="*", metavar="PATH", help="files or directories (default: all)")

    sub.add_parser("edit", parents=[colorp, worktreep],
                   help=f"open {REGISTRY} in the editor, then check and stage it")

    p = sub.add_parser("verify", parents=[colorp, remotep],
                       help="filter the synced assets again and compare with the recorded base")
    p.add_argument("paths", nargs="*", metavar="PATH", help="files or directories (default: all)")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="first name where each entry comes from (as status -v)")

    p = sub.add_parser("rm", parents=[colorp],
                       help="remove entries and their files (like 'git rm'; staged)")
    p.add_argument("paths", nargs="+", metavar="PATH", help="files or directories")
    p.add_argument("-f", "--force", action="store_true",
                   help="also with uncommitted changes (they are lost)")
    p.add_argument("-n", "--dry-run", action="store_true", help="only show what would be done")

    p = sub.add_parser("unlink", parents=[colorp], help="remove entries (the files are kept)")
    p.add_argument("paths", nargs="+", metavar="PATH", help="files or directories")
    p.add_argument("-n", "--dry-run", action="store_true", help="only show what would be done")

    p = sub.add_parser("mv", parents=[colorp], help="move a file or directory, keeping its entry")
    p.add_argument("src", metavar="OLD", help="synced file or directory, or a directory with entries in it")
    p.add_argument("dst", metavar="NEW", help="new path or existing directory")
    p.add_argument("-n", "--dry-run", action="store_true", help="only show what would be done")

    p = sub.add_parser("source", parents=[colorp],
                       help="list or change the [source]s (like 'git remote'), list their releases, map them "
                            "to local folders")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="list with URL, type and file count")
    actions = p.add_subparsers(dest="action", metavar="ACTION")
    a = actions.add_parser("rename", parents=[colorp, worktreep],
                           help="rename a source and all references to it")
    a.add_argument("name", metavar="OLD", help="key of the [source]")
    a.add_argument("value", metavar="NEW", help="its new key")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")
    a = actions.add_parser("set", parents=[colorp, worktreep],
                           help="change the URL or type of a source; without options: show it",
                           description="Change the URL or type of a source. Without options: "
                                       "show it as the source set command that gives it.")
    a.add_argument("name", nargs="?", metavar="NAME", help="key of the [source]")
    a.add_argument("--url", metavar="URL", help="another URL, e.g. after the project moved")
    g = a.add_mutually_exclusive_group()
    g.add_argument("--type", choices=sorted(PLATFORMS), metavar="|".join(sorted(PLATFORMS)), help="platform of the URL's host")
    g.add_argument("--no-type", action="store_true",
                   help="derive the platform from the host again")
    a.add_argument("--list", action="store_true",
                   help="show all sources as source set commands, one per line")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")
    a = actions.add_parser("map", parents=[colorp],
                           help="take the releases of a source from a local folder (local "
                                "development, tests); this repository's config, --global: all")
    a.add_argument("source", nargs="?", metavar="URL|SOURCE",
                   help="source URL, or the name of a [source] (without DIR: list its mappings)")
    a.add_argument("dir", nargs="?", metavar="DIR",
                   help="local folder: one subdirectory per release, named like its tag, "
                        "with the assets")
    a.add_argument("--flat", action="store_true",
                   help="DIR has the assets of all releases as files: a release is named like "
                        "the file without its extension (rel1.7z, rel1.xml -> rel1)")
    a.add_argument("--pattern", metavar="PATTERN",
                   help="only the subdirectories (--flat: files) matching it, e.g. 'tool-*': "
                        "several sources can share a folder")
    a.add_argument("--sort", choices=("date", "name"), metavar="date|name",
                   help="which release is newest: the one with the newest files (date, the "
                        "default) or the greatest name (e.g. rel20261022; compared character by "
                        "character)")
    a.add_argument("--unset", action="store_true", help="remove the mapping")
    a.add_argument("--global", dest="glob", action="store_true",
                   help="in the global git config, for all repositories")

    a = actions.add_parser("releases", parents=[colorp, remotep],
                           help="list the releases of a source or project (and their assets)",
                           description="List the releases of a source or project, newest first (and their assets) - also outside a repository, with a URL.")
    releases_options(a, "also list the assets, with their sizes (GitLab reports none)")
    a.add_argument("source", metavar="URL|SOURCE",
                   help=f"name of a [source] in {REGISTRY}, or URL (owner/repo: github.com)")
    a.add_argument("--release", metavar="TAG|PATTERN",
                   help="only the releases whose tag matches (default: all)")
    a.add_argument("--type", choices=sorted(PLATFORMS), metavar="|".join(sorted(PLATFORMS)),
                   help="platform of the URL's host (default: derived from it)")

    p = sub.add_parser("filter", parents=[colorp],
                       help="list, show, change, test or trust the named filters [filter \"NAME\"]")
    actions = p.add_subparsers(dest="action", metavar="ACTION")
    a = actions.add_parser("show", parents=[colorp], help="the steps of a filter",
                           description="Show the steps of a filter.")
    a.add_argument("name", metavar="NAME", help="name of the filter")
    a = actions.add_parser("add", parents=[colorp, filterp, worktreep],
                           help="define a new filter with the steps given (in this order)")
    a.add_argument("name", metavar="NAME", help="name of the new filter")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")
    a = actions.add_parser("set", parents=[colorp, filterp, worktreep],
                           help="replace the steps of a filter (in the order given); "
                                "without steps: show it",
                           description="Replace the steps of a filter (in the order given). "
                                       "Without steps: show it as the filter set command "
                                       "that gives it.")
    a.add_argument("name", nargs="?", metavar="NAME", help="name of the filter")
    a.add_argument("--list", action="store_true",
                   help="show all filters as filter set commands, one per line")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")
    a = actions.add_parser("test", parents=[colorp, remotep],
                           help="apply a filter to local files or to the assets of a release, "
                                "and list or write the result (nothing else changes)")
    a.add_argument("name", metavar="NAME", help="name of the filter")
    a.add_argument("files", nargs="*", metavar="FILE",
                   help="input files, as if they were the assets (a directory: its files)")
    a.add_argument("--source", metavar="URL|SOURCE",
                   help="the input: the assets of a release of this source (the latest; "
                        "--release: another, as for add)")
    a.add_argument("--release", metavar="TAG|PATTERN", help="with --source: as for add")
    a.add_argument("--prerelease", action="store_true", help="with --source: as for add")
    a.add_argument("--type", choices=sorted(PLATFORMS), metavar="|".join(sorted(PLATFORMS)), help="with --source: as for add")
    g = a.add_mutually_exclusive_group()
    g.add_argument("--asset", metavar="PATTERN", action="append",
                   help="with --source: only the assets matching the pattern (repeat for "
                        "more; default: '*', all)")
    g.add_argument("--no-asset", action="store_true",
                   help="with --source: only the source code archive (--sourcecode)")
    a.add_argument("--exclude-asset", metavar="PATTERN", action="append",
                   help="with --source: not the assets matching the pattern (repeat for more)")
    a.add_argument("--sourcecode", metavar="FORMAT",
                   help="with --source: the source code archive (as for add)")
    a.add_argument("-o", "--output", metavar="DIR",
                   help="write the result to DIR (new or empty) instead of listing it")
    a = actions.add_parser("rename", parents=[colorp, worktreep],
                           help="rename a filter and the steps using it")
    a.add_argument("name", metavar="OLD", help="name of the filter")
    a.add_argument("value", metavar="NEW", help="its new name")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")
    a = actions.add_parser("remove", parents=[colorp, worktreep], help="remove an unused filter")
    a.add_argument("name", metavar="NAME", help="name of the filter")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would change")
    a = actions.add_parser("trust", parents=[colorp],
                           help="list the filters that run commands; trust them in this repository")
    a.add_argument("names", nargs="*", metavar="NAME", help="filters to trust")
    a.add_argument("--all", action="store_true", help="trust all filters that run commands")
    a.add_argument("--revoke", action="store_true", help="no longer trust the filters NAME")

    p = sub.add_parser("cache", parents=[colorp],
                       help="show, list or clean up the download cache")
    actions = p.add_subparsers(dest="action", metavar="ACTION")
    actions.add_parser("list", parents=[colorp],
                       help="the files, most recently used first: size, last used, what it is",
                       description="List the cached files, most recently used first: size, "
                                   "last used, what it is.")
    a = actions.add_parser("prune", parents=[colorp],
                           help="remove what wasn't used for a while (default: the configured "
                                "limits, assetsync.cacheMaxAge / cacheMaxSize)")
    a.add_argument("--older-than", metavar="DAYS",
                   help="what wasn't used for DAYS days (0 or off: no age limit)")
    a.add_argument("--max-size", metavar="SIZE",
                   help="then the least recently used, down to SIZE (e.g. 500M, 2G; 0 or "
                        "off: no size limit)")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would be removed")
    a = actions.add_parser("clear", parents=[colorp], help="remove everything",
                           description="Remove everything from the download cache.")
    a.add_argument("-n", "--dry-run", action="store_true", help="only show what would be removed")
    actions.add_parser("dir", parents=[colorp], help="print the cache's directory")

    p = sub.add_parser("hooks", parents=[colorp],
                       help="show, install or remove the pre-commit/pre-push hooks",
                       description="Show the state of the pre-commit/pre-push hooks of "
                                   "git-assetsync, install or remove them. pre-commit checks "
                                   "what a commit takes, pre-push that the releases of a push "
                                   "are published.")
    actions = p.add_subparsers(dest="action", metavar="ACTION")
    a = actions.add_parser("install", parents=[colorp],
                           help="install the hooks, or update them (removes the post-merge "
                                "hook of older versions)",
                           description="Install the pre-commit/pre-push hooks of git-assetsync, "
                                       "or update them; removes the post-merge hook of older "
                                       "versions.")
    a.add_argument("--force", action="store_true",
                   help="add our lines to existing hooks of other tools (right after the #! line)")
    actions.add_parser("uninstall", parents=[colorp],
                       help="remove the hooks (only our lines from hooks of other tools)")
    # what the installed hooks run - not in the list (hooks is for people);
    # OLD_HOOKS: do nothing
    p = sub.add_parser("hook", parents=[colorp], help=argparse.SUPPRESS,
                       description="Run the checks of an installed hook (called by the hooks).")
    p.add_argument("name", choices=list(HOOKS) + list(OLD_HOOKS), metavar="|".join(HOOKS),
                   help="the hook")
    p.add_argument("hook_args", nargs=argparse.REMAINDER, metavar="ARG", help="the hook's arguments")
    describe_commands(ap)
    sub.help = argparse.SUPPRESS      # the grouped list (MainParser) instead of argparse's

    extra = []
    if argv and argv[0] in ("diff", "difftool") and "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    # argparse (3.14+) colors only on a terminal: decided here instead, like
    # for all other output (--color=always also in a pipe); as git-filesync
    saved = os.environ.get("PYTHON_COLORS")
    if color:
        os.environ["PYTHON_COLORS"] = "1" if color["color"] else "0"
    try:
        args = ap.parse_args(argv)
    finally:
        if color:
            os.environ.pop("PYTHON_COLORS", None)
            if saved is not None:
                os.environ["PYTHON_COLORS"] = saved
    if not args.cmd:
        args = ap.parse_args(["status"])
    args.extra = extra
    if args.cmd == "hook" and args.name in OLD_HOOKS:   # until the next hooks install
        return EXIT_OK
    # commands that only look stop when nobody reads their output any more
    PipeGuard.stop = only_looks(args)
    repo = None
    try:
        try:
            repo = Repo()
        except FsError:
            repo = None
        setup_colors(color_mode(argv))
        if args.cmd == "cache":               # also outside a repository
            return cmd_cache(args)
        if args.cmd == "source" and args.action == "map":   # --global: also outside one
            return cmd_map(args, repo)
        if not getattr(args, "remote", False):    # --remote: none this once
            MAPPINGS.update((norm_url(m.url), m) for m in local_mappings())
        if args.cmd == "source" and args.action == "releases":   # also outside a repository
            return cmd_releases(Context(args), repo, args)
        if repo is None:
            raise FsError("not inside a Git working tree")
        if args.cmd == "hooks":
            return cmd_hooks(repo, args)
        if args.cmd == "hook":        # only looks
            with repo.scratch():
                return cmd_hook(repo, args)
        ctx = Context(args)
        if args.cmd in ("status", "diff", "difftool", "releases"):   # they only look
            with repo.scratch():
                return {"status": cmd_status, "diff": cmd_diff,
                        "difftool": cmd_difftool, "releases": cmd_entry_releases}[args.cmd](
                            ctx, repo, args)
        command = cmd_trust if args.cmd == "filter" and args.action == "trust" else {
            "pull": cmd_pull, "add": cmd_add, "edit": cmd_edit, "set": cmd_set,
            "unlink": cmd_unlink, "mv": cmd_mv, "restore": cmd_restore, "rm": cmd_rm,
            "source": cmd_source, "filter": cmd_filter, "verify": cmd_verify}[args.cmd]
        repo.dry_run = getattr(args, "dry_run", False)
        AUTO_PRUNE["on"] = not repo.dry_run
        if repo.dry_run:      # done as without -n, only nothing is written
            with repo.scratch():
                return command(ctx, repo, args)
        return command(ctx, repo, args)
    except FsError as e:
        error(str(e))
        return EXIT_ERROR
    except BrokenPipeError:       # PipeGuard: the reader is gone
        raise
    except OSError as e:          # e.g. a file where a directory is needed, no permission
        name = e.filename and (shown_path(repo, e.filename) if repo else str(e.filename))
        error(f"{name}: {e.strerror}" if name and e.strerror else str(e))
        return EXIT_ERROR
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())

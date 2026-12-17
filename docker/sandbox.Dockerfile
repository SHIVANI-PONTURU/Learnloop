# LearnLoop sandbox image with common learning libraries (author ask, 2026-07:
# "the system currently lacks advanced libraries").
#
# Build once:
#   docker build -t learnloop-sandbox -f docker/sandbox.Dockerfile .
# Then point the sandbox at it in .env:
#   LEARNLOOP_SANDBOX_IMAGE=learnloop-sandbox
#
# Both deploy scripts build this on the instance before compose restarts the
# app, because the tag is local: it is on no registry, so DockerSandbox's
# _ensure_image() fallback (`docker pull`) cannot recover a missing build. It
# would fail inside a learner's turn instead.
#
# All the container hardening (no network, read-only fs, caps dropped, non-root,
# memory/CPU/pid caps) is applied at RUN time by DockerSandbox — the image only
# decides which libraries the learner's code can import.
#
# The default 256m/5s caps are kept, against the earlier note here that pandas
# would need 512m. Measured on the t3.small instance, 2026-08-05:
#   pandas frame + describe      1.0s
#   matplotlib import + savefig  1.5s
#   pandas + numpy + bar plot    1.8s
#   1,000,000 x 8 frame (64 MB)  2.0s
# All four pass at 256m, so the bump was unnecessary — and on a 1.9 GiB box
# where every sandbox is a sibling container, 256m is the safer number under
# concurrent runs. Worst case is 2.0s against the 5s timeout. Re-measure before
# adding a library heavier than these.
FROM python:3.12-slim

# Pinned, not floating. This is a dissertation artefact: a learner's code can
# behave differently across a pandas major, so a rebuild months from now must
# reproduce the environment the study ran on. An unavailable pin fails the
# build loudly, which is the point — silent version drift would not.
RUN pip install --no-cache-dir \
    numpy==2.1.3 \
    pandas==2.2.3 \
    matplotlib==3.9.2 \
    sympy==1.13.3 \
    pytest==8.3.3

# Headless matplotlib, set here rather than left to autodetection.
#
# MPLBACKEND=Agg: there is no display in the container, so matplotlib would
# probe for one on every import. Agg is the file/buffer renderer, so plotting
# code runs to completion instead of erroring. Note plt.show() is then a silent
# no-op — the studio has no route to return an image to the chat, so plots are
# computed but not seen.
#
# MPLCONFIGDIR=/tmp is load-bearing under the hardening. The root filesystem is
# read-only and the runtime user is 65534 (nobody), whose home is not writable,
# so matplotlib would fall back to a temp dir and print "Matplotlib created a
# temporary cache directory..." to STDERR on every single import. Learners see
# stderr, so that warning would read as their bug. /tmp is the one writable
# mount (tmpfs, wiped per run).
ENV MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp \
    HOME=/tmp

# Match the runtime user (nobody) so nothing in the image is owned by root
# that the code could care about; the fs is read-only at run time anyway.
USER 65534:65534

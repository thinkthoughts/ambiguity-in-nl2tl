# Independent VPS acceptance

For an operator other than the implementer, on a host other than the build host. Case `A08-second-host` stays `NOT_RUN` until this is done.

**Needs:** Linux x86_64, `git curl tar bzip2 sha256sum`, about 1.2 GB free, no root, no API key. About 4 minutes on two cores.

```sh
set -eu
SHA=<commit from the handoff message>
df -h ~                                             # preflight: 1.2 GB free
mkdir ~/rlt-amb-accept && cd ~/rlt-amb-accept
git clone --branch rlt-amb-001 https://github.com/thinkthoughts/ambiguity-in-nl2tl repo    # full clone, no --depth
cd repo && git checkout --detach "$SHA" && test "$(git rev-parse HEAD)" = "$SHA"
A=research/rlt-amb-001/001A
bash $A/scripts/setup_env.sh ../env
bash $A/scripts/run_all.sh   ../env ../replay
bash $A/scripts/verify.sh    ../env ../replay
```

After `setup_env.sh` the replay is offline and can be run with networking disabled.

## Accept when

1. `verify.sh` prints `REPLAY MATCHES` and exits 0.
2. The status digest is `7b60cb68b2682b81da4f204d363e5cd353822dad0758335cc63a525105a6593f`.
3. Counts are 6,954 cases: 6,786 `PASS`, 6 `FAIL`, 161 `BLOCKED`, 1 `NOT_RUN`. The six `FAIL`s are findings about published statements and are part of the expected result.
4. The registration came first: `git log --oneline -- $A` shows the protocol (`0f99a46`), toolchain lock (`e441300`) and addendum (`f812f51`) before the implementation (`a503c47`).

`verify.sh` compares results byte for byte. Logs and witness words are sealed but are expected to differ, because they hold times and solver-chosen examples.

## Challenge, beyond replay

A matching replay shows reproducibility. To probe correctness, a reviewer can:

- write formula/word pairs by hand and compare `rltamb/lasso.py` with their own values;
- edit one byte of `hard_benchmark/items.json` in a scratch clone and confirm that `A01-digests` and `A01-tree` fail;
- read the paper's tables against `evidence/results/published_comparison.json`, which would close `A01-paper-tables`.

Record host, date, operator, commit, the full `verify.sh` output and `replay/logs/host.txt`. Acceptance of 001A authorises nothing in 001B, 001C or 001D.

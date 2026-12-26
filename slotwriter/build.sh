#!/bin/sh
set -eu
cd "$(dirname "$0")"
N=../northstar
cc -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror -O2 -I$N/include nsmark.c $N/src/marker_codec.c $N/src/boot_state.c $N/src/txn.c $N/src/efi_storage.c $N/src/loader_policy.c -o nsmark

/* nsmark <dir> init|stage|pending|boot|healthy|fail|show
 * Boot-state steps built on the NORTHSTAR marker library. Host-side only. */
#include "northstar/boot_state.h"
#include "northstar/txn.h"
#include <stdio.h>
#include <string.h>

static char A[4000], B[4000];
static ns_marker m;
static int save(void) { return ns_marker_save(A, B, &m) == NS_OK; }
static int go(ns_state to) {
    if (ns_transition_ok((ns_state)m.state, to) != NS_OK) return 0;
    m.state = (uint8_t)to;
    return save();
}
static void stable(void) { m.candidate = m.active; m.attempts = m.good_boots = 0; }
static int rollback(void) {
    if (!go(NS_ROLLING_BACK)) return 0;
    stable();
    return go(NS_STABLE);
}
static int commit(void) { m.active = m.candidate; stable(); return go(NS_STABLE); }

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    snprintf(A, sizeof A, "%s/marker-a", argv[1]);
    snprintf(B, sizeof B, "%s/marker-b", argv[1]);
    const char *c = argv[2];
    ns_err e = ns_marker_load_best(A, B, &m);
    int ok = 0;
    if (!strcmp(c, "init")) {
        if (e == NS_OK) ok = 1;
        else { memset(&m, 0, sizeof m); m.state = NS_STABLE; m.max_attempts = 3; ok = save(); }
    } else if (e != NS_OK) {
        fprintf(stderr, "no valid marker: %s\n", ns_err_name(e));
        return 20;
    } else if (!strcmp(c, "show")) ok = 1;
    else if (!strcmp(c, "stage")) {
        if (m.state == NS_STABLE) { m.candidate = m.active ^ 1; ok = go(NS_STAGING); }
    } else if (!strcmp(c, "pending")) ok = go(NS_PENDING);
    else if (!strcmp(c, "boot")) { /* finish interrupted work, then count the attempt */
        if (m.state == NS_STAGING) { stable(); ok = go(NS_STABLE); }
        else if (m.state == NS_COMMITTING) ok = commit();
        else if (m.state == NS_ROLLING_BACK) { stable(); ok = go(NS_STABLE); }
        else if (m.state == NS_STABLE) ok = 1;
        else if (m.attempts >= m.max_attempts) ok = rollback();
        else { m.attempts++; ok = save(); }
    } else if (!strcmp(c, "healthy")) { /* each boot may be confirmed once */
        if ((m.state == NS_PENDING || m.state == NS_PROBATION) && m.attempts > m.good_boots) {
            ok = m.state == NS_PROBATION || go(NS_PROBATION);
            if (ok) { m.good_boots++; ok = save(); }
            if (ok && m.good_boots >= 2) ok = go(NS_COMMITTING) && commit();
        }
    } else if (!strcmp(c, "fail")) {
        if (m.state == NS_PENDING || m.state == NS_PROBATION) ok = rollback();
    } else return 2;
    if (!ok) { fprintf(stderr, "not allowed in state %s\n", ns_state_name((ns_state)m.state)); return 1; }
    int slot = (m.state == NS_PENDING || m.state == NS_PROBATION) ? m.candidate : m.active;
    printf("state=%s active=%c boot=%c attempts=%u good=%u\n", ns_state_name((ns_state)m.state),
           'A' + m.active, 'A' + slot, m.attempts, m.good_boots);
    return 0;
}

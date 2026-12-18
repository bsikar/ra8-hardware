/*
 * Native C11 + Win32 Multithreaded PathFinder 3D A* Accelerator for route_pcb.py
 * Compiled automatically or manually via:
 *   zig cc -O3 -shared -target x86_64-windows-gnu scripts/astar_pf_native.c -o scripts/astar_pf_native.dll
 */

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <process.h>
#include <windows.h>
#define EXPORT __declspec(dllexport)
#else
#include <pthread.h>
#define EXPORT __attribute__((visibility("default")))
#endif

#define NL_FIXED 5

typedef struct {
    float f;
    float g;
    int32_t node;
} HeapNode;

typedef struct {
    float x, y, hx, hy, cos_a, sin_a, drill_r, clr;
    int32_t net_id;
    int32_t is_circle;
    int32_t is_npth;
} CPad;

typedef struct {
    float x, y, diam, drill, clr;
    int32_t net_id;
} CVia;

typedef struct {
    float x0, y0, x1, y1, width, clr;
    int32_t net_id;
    int32_t layer;
} CSeg;

typedef struct {
    int32_t nx_b, ny_b;
    float board_w, board_h, corner_r;
    float min_space, min_h2c, min_h2h, min_edge;
    float rf[8]; /* two RF keepouts: kx0,ky0,kx1,ky1 */

    const CPad *pads;
    int32_t n_pads;
    int32_t *pad_off; /* size nx_b*ny_b + 1 */
    int32_t *pad_idx;

    const CVia *vias;
    int32_t n_vias;
    int32_t *via_off; /* size nx_b*ny_b + 1 */
    int32_t *via_idx;

    const CSeg *segs;
    int32_t n_segs;
    int32_t *seg_off[NL_FIXED]; /* size nx_b*ny_b + 1 per layer */
    int32_t *seg_idx[NL_FIXED];
} LockedScene;

typedef int (*PyViaOkCb)(int32_t gx, int32_t gy, int32_t net_id);

static inline float dist_pt_seg_c(float px, float py, float x0, float y0, float x1, float y1) {
    float dx = x1 - x0;
    float dy = y1 - y0;
    float l2 = dx * dx + dy * dy;
    if (l2 <= 1e-12f) {
        return hypotf(px - x0, py - y0);
    }
    float t = ((px - x0) * dx + (py - y0) * dy) / l2;
    if (t < 0.0f) t = 0.0f;
    else if (t > 1.0f) t = 1.0f;
    return hypotf(px - (x0 + t * dx), py - (y0 + t * dy));
}

static inline float dist_pt_aabb_c(float px, float py, float hx, float hy) {
    float dx = fabsf(px) - hx;
    float dy = fabsf(py) - hy;
    if (dx <= 0.0f && dy <= 0.0f) return 0.0f;
    if (dx < 0.0f) dx = 0.0f;
    if (dy < 0.0f) dy = 0.0f;
    return hypotf(dx, dy);
}

static inline float dist_pt_pad_copper_c(float px, float py, const CPad *p) {
    float dx = px - p->x;
    float dy = py - p->y;
    if (p->is_circle) {
        float d = hypotf(dx, dy) - p->hx;
        return d > 0.0f ? d : 0.0f;
    }
    float lx = dx * p->cos_a - dy * p->sin_a;
    float ly = dx * p->sin_a + dy * p->cos_a;
    return dist_pt_aabb_c(lx, ly, p->hx, p->hy);
}

static inline int inside_board_edge_c(const LockedScene *sc, float x, float y, float margin) {
    float bw = sc->board_w, bh = sc->board_h, r = sc->corner_r;
    if (x < margin || x > bw - margin || y < margin || y > bh - margin) return 0;
    float eff_r = r - margin;
    if (eff_r < 0.0f) eff_r = 0.0f;
    float eff_r2 = eff_r * eff_r;
    if (x < r && y < r) return (x - r) * (x - r) + (y - r) * (y - r) <= eff_r2;
    if (x > bw - r && y < r) return (x - (bw - r)) * (x - (bw - r)) + (y - r) * (y - r) <= eff_r2;
    if (x > bw - r && y > bh - r) return (x - (bw - r)) * (x - (bw - r)) + (y - (bh - r)) * (y - (bh - r)) <= eff_r2;
    if (x < r && y > bh - r) return (x - r) * (x - r) + (y - (bh - r)) * (y - (bh - r)) <= eff_r2;
    return 1;
}

static inline int pt_in_rf_keepout_c(const LockedScene *sc, float x, float y, float pad_r) {
    for (int i = 0; i < 2; ++i) {
        const float *k = &sc->rf[i * 4];
        if (k[0] - pad_r <= x && x <= k[2] + pad_r && k[1] - pad_r <= y && y <= k[3] + pad_r) {
            return 1;
        }
    }
    return 0;
}

static int exact_via_ok_locked_c(
    const LockedScene *sc,
    float x, float y, float diam, float drill,
    int32_t net_id, float my_clr
) {
    float r_cu = diam * 0.5f;
    float r_dr = drill * 0.5f;
    if (!inside_board_edge_c(sc, x, y, sc->min_edge + r_cu)) return 0;
    if (pt_in_rf_keepout_c(sc, x, y, r_cu + 0.20f)) return 0;

    int bx0 = (int)floorf(x - 0.8f); if (bx0 < 0) bx0 = 0;
    int bx1 = (int)floorf(x + 0.8f); if (bx1 >= sc->nx_b) bx1 = sc->nx_b - 1;
    int by0 = (int)floorf(y - 0.8f); if (by0 < 0) by0 = 0;
    int by1 = (int)floorf(y + 0.8f); if (by1 >= sc->ny_b) by1 = sc->ny_b - 1;

    float min_space = sc->min_space;
    float min_h2c = sc->min_h2c;
    float min_h2h = sc->min_h2h;
    int nx_b = sc->nx_b;

    /* Pads */
    for (int bx = bx0; bx <= bx1; ++bx) {
        for (int by = by0; by <= by1; ++by) {
            int cell = by * nx_b + bx;
            int a = sc->pad_off[cell], b = sc->pad_off[cell + 1];
            for (int k = a; k < b; ++k) {
                const CPad *p = &sc->pads[sc->pad_idx[k]];
                if (p->net_id == net_id && !p->is_npth) {
                    if (p->drill_r > 0.0f && hypotf(x - p->x, y - p->y) < p->drill_r + r_dr + 0.25f) return 0;
                    continue;
                }
                float d_cu = dist_pt_pad_copper_c(x, y, p);
                float clr = my_clr > min_space ? my_clr : min_space;
                if (p->clr > clr) clr = p->clr;
                if (!p->is_npth) {
                    if (d_cu < r_cu + clr || d_cu < r_dr + min_h2c) return 0;
                }
                if (p->drill_r > 0.0f) {
                    float dc = hypotf(x - p->x, y - p->y);
                    if (dc < p->drill_r + r_dr + min_h2h || dc < p->drill_r + r_cu + min_h2c) return 0;
                }
            }
        }
    }

    /* Locked Vias */
    for (int bx = bx0; bx <= bx1; ++bx) {
        for (int by = by0; by <= by1; ++by) {
            int cell = by * nx_b + bx;
            int a = sc->via_off[cell], b = sc->via_off[cell + 1];
            for (int k = a; k < b; ++k) {
                const CVia *vo = &sc->vias[sc->via_idx[k]];
                float dc = hypotf(x - vo->x, y - vo->y);
                if (vo->net_id == net_id) {
                    if (dc < vo->drill * 0.5f + r_dr + min_h2h) return 0;
                    continue;
                }
                float clr = my_clr > min_space ? my_clr : min_space;
                if (vo->clr > clr) clr = vo->clr;
                float hc1 = vo->drill * 0.5f + r_cu;
                float hc2 = vo->diam * 0.5f + r_dr;
                float hc = hc1 > hc2 ? hc1 : hc2;
                if (dc < vo->diam * 0.5f + r_cu + clr || dc < vo->drill * 0.5f + r_dr + min_h2h || dc < hc + min_h2c) {
                    return 0;
                }
            }
        }
    }

    /* Locked Segs across all 5 routing layers */
    for (int l = 0; l < NL_FIXED; ++l) {
        const int32_t *off = sc->seg_off[l];
        const int32_t *idx = sc->seg_idx[l];
        for (int bx = bx0; bx <= bx1; ++bx) {
            for (int by = by0; by <= by1; ++by) {
                int cell = by * nx_b + bx;
                int a = off[cell], b = off[cell + 1];
                for (int k = a; k < b; ++k) {
                    const CSeg *so = &sc->segs[idx[k]];
                    if (so->net_id == net_id) continue;
                    float d = dist_pt_seg_c(x, y, so->x0, so->y0, so->x1, so->y1);
                    float clr = my_clr > min_space ? my_clr : min_space;
                    if (so->clr > clr) clr = so->clr;
                    float r1 = r_cu + so->width * 0.5f + clr;
                    float r2 = r_dr + so->width * 0.5f + min_h2c;
                    if (d < (r1 > r2 ? r1 : r2)) return 0;
                }
            }
        }
    }
    return 1;
}

EXPORT LockedScene *create_locked_scene(
    int32_t nx_b, int32_t ny_b,
    float board_w, float board_h, float corner_r,
    float min_space, float min_h2c, float min_h2h, float min_edge,
    const float *rf,
    const CPad *pads, int32_t n_pads,
    const CVia *vias, int32_t n_vias,
    const CSeg *segs, int32_t n_segs
) {
    LockedScene *sc = (LockedScene *)calloc(1, sizeof(LockedScene));
    if (!sc) return NULL;
    sc->nx_b = nx_b; sc->ny_b = ny_b;
    sc->board_w = board_w; sc->board_h = board_h; sc->corner_r = corner_r;
    sc->min_space = min_space; sc->min_h2c = min_h2c; sc->min_h2h = min_h2h; sc->min_edge = min_edge;
    memcpy(sc->rf, rf, 8 * sizeof(float));

    int n_cells = nx_b * ny_b;

    /* Copy arrays so scene owns its contiguous flat memory */
    CPad *cpads = (CPad *)malloc((size_t)(n_pads > 0 ? n_pads : 1) * sizeof(CPad));
    CVia *cvias = (CVia *)malloc((size_t)(n_vias > 0 ? n_vias : 1) * sizeof(CVia));
    CSeg *csegs = (CSeg *)malloc((size_t)(n_segs > 0 ? n_segs : 1) * sizeof(CSeg));
    if (n_pads > 0) memcpy(cpads, pads, (size_t)n_pads * sizeof(CPad));
    if (n_vias > 0) memcpy(cvias, vias, (size_t)n_vias * sizeof(CVia));
    if (n_segs > 0) memcpy(csegs, segs, (size_t)n_segs * sizeof(CSeg));
    sc->pads = cpads; sc->n_pads = n_pads;
    sc->vias = cvias; sc->n_vias = n_vias;
    sc->segs = csegs; sc->n_segs = n_segs;

    /* Build pad spatial index */
    sc->pad_off = (int32_t *)calloc((size_t)n_cells + 1, sizeof(int32_t));
    for (int i = 0; i < n_pads; ++i) {
        const CPad *p = &cpads[i];
        float ex = fabsf(p->hx * p->cos_a) + fabsf(p->hy * p->sin_a);
        float ey = fabsf(p->hx * p->sin_a) + fabsf(p->hy * p->cos_a);
        float rm = ex > ey ? ex : ey;
        if (p->drill_r > rm) rm = p->drill_r;
        int x0 = (int)floorf(p->x - rm - 0.5f); if (x0 < 0) x0 = 0;
        int x1 = (int)floorf(p->x + rm + 0.5f); if (x1 >= nx_b) x1 = nx_b - 1;
        int y0 = (int)floorf(p->y - rm - 0.5f); if (y0 < 0) y0 = 0;
        int y1 = (int)floorf(p->y + rm + 0.5f); if (y1 >= ny_b) y1 = ny_b - 1;
        for (int by = y0; by <= y1; ++by)
            for (int bx = x0; bx <= x1; ++bx)
                sc->pad_off[by * nx_b + bx + 1]++;
    }
    for (int c = 1; c <= n_cells; ++c) sc->pad_off[c] += sc->pad_off[c - 1];
    sc->pad_idx = (int32_t *)malloc((size_t)(sc->pad_off[n_cells] > 0 ? sc->pad_off[n_cells] : 1) * sizeof(int32_t));
    int32_t *cur = (int32_t *)malloc((size_t)n_cells * sizeof(int32_t));
    memcpy(cur, sc->pad_off, (size_t)n_cells * sizeof(int32_t));
    for (int i = 0; i < n_pads; ++i) {
        const CPad *p = &cpads[i];
        float ex = fabsf(p->hx * p->cos_a) + fabsf(p->hy * p->sin_a);
        float ey = fabsf(p->hx * p->sin_a) + fabsf(p->hy * p->cos_a);
        float rm = ex > ey ? ex : ey;
        if (p->drill_r > rm) rm = p->drill_r;
        int x0 = (int)floorf(p->x - rm - 0.5f); if (x0 < 0) x0 = 0;
        int x1 = (int)floorf(p->x + rm + 0.5f); if (x1 >= nx_b) x1 = nx_b - 1;
        int y0 = (int)floorf(p->y - rm - 0.5f); if (y0 < 0) y0 = 0;
        int y1 = (int)floorf(p->y + rm + 0.5f); if (y1 >= ny_b) y1 = ny_b - 1;
        for (int by = y0; by <= y1; ++by)
            for (int bx = x0; bx <= x1; ++bx) {
                int c = by * nx_b + bx;
                sc->pad_idx[cur[c]++] = i;
            }
    }
    free(cur);

    /* Build via spatial index */
    sc->via_off = (int32_t *)calloc((size_t)n_cells + 1, sizeof(int32_t));
    for (int i = 0; i < n_vias; ++i) {
        int bx = (int)floorf(cvias[i].x);
        int by = (int)floorf(cvias[i].y);
        if (bx >= 0 && bx < nx_b && by >= 0 && by < ny_b) sc->via_off[by * nx_b + bx + 1]++;
    }
    for (int c = 1; c <= n_cells; ++c) sc->via_off[c] += sc->via_off[c - 1];
    sc->via_idx = (int32_t *)malloc((size_t)(sc->via_off[n_cells] > 0 ? sc->via_off[n_cells] : 1) * sizeof(int32_t));
    cur = (int32_t *)malloc((size_t)n_cells * sizeof(int32_t));
    memcpy(cur, sc->via_off, (size_t)n_cells * sizeof(int32_t));
    for (int i = 0; i < n_vias; ++i) {
        int bx = (int)floorf(cvias[i].x);
        int by = (int)floorf(cvias[i].y);
        if (bx >= 0 && bx < nx_b && by >= 0 && by < ny_b) {
            int c = by * nx_b + bx;
            sc->via_idx[cur[c]++] = i;
        }
    }
    free(cur);

    /* Build seg spatial index per layer */
    for (int l = 0; l < NL_FIXED; ++l) {
        sc->seg_off[l] = (int32_t *)calloc((size_t)n_cells + 1, sizeof(int32_t));
    }
    for (int i = 0; i < n_segs; ++i) {
        const CSeg *s = &csegs[i];
        int l = s->layer;
        if (l < 0 || l >= NL_FIXED) continue;
        float xmn = s->x0 < s->x1 ? s->x0 : s->x1;
        float xmx = s->x0 > s->x1 ? s->x0 : s->x1;
        float ymn = s->y0 < s->y1 ? s->y0 : s->y1;
        float ymx = s->y0 > s->y1 ? s->y0 : s->y1;
        int x0 = (int)floorf(xmn - 0.5f); if (x0 < 0) x0 = 0;
        int x1 = (int)floorf(xmx + 0.5f); if (x1 >= nx_b) x1 = nx_b - 1;
        int y0 = (int)floorf(ymn - 0.5f); if (y0 < 0) y0 = 0;
        int y1 = (int)floorf(ymx + 0.5f); if (y1 >= ny_b) y1 = ny_b - 1;
        for (int by = y0; by <= y1; ++by)
            for (int bx = x0; bx <= x1; ++bx)
                sc->seg_off[l][by * nx_b + bx + 1]++;
    }
    for (int l = 0; l < NL_FIXED; ++l) {
        for (int c = 1; c <= n_cells; ++c) sc->seg_off[l][c] += sc->seg_off[l][c - 1];
        sc->seg_idx[l] = (int32_t *)malloc((size_t)(sc->seg_off[l][n_cells] > 0 ? sc->seg_off[l][n_cells] : 1) * sizeof(int32_t));
    }
    int32_t *cur_s[NL_FIXED];
    for (int l = 0; l < NL_FIXED; ++l) {
        cur_s[l] = (int32_t *)malloc((size_t)n_cells * sizeof(int32_t));
        memcpy(cur_s[l], sc->seg_off[l], (size_t)n_cells * sizeof(int32_t));
    }
    for (int i = 0; i < n_segs; ++i) {
        const CSeg *s = &csegs[i];
        int l = s->layer;
        if (l < 0 || l >= NL_FIXED) continue;
        float xmn = s->x0 < s->x1 ? s->x0 : s->x1;
        float xmx = s->x0 > s->x1 ? s->x0 : s->x1;
        float ymn = s->y0 < s->y1 ? s->y0 : s->y1;
        float ymx = s->y0 > s->y1 ? s->y0 : s->y1;
        int x0 = (int)floorf(xmn - 0.5f); if (x0 < 0) x0 = 0;
        int x1 = (int)floorf(xmx + 0.5f); if (x1 >= nx_b) x1 = nx_b - 1;
        int y0 = (int)floorf(ymn - 0.5f); if (y0 < 0) y0 = 0;
        int y1 = (int)floorf(ymx + 0.5f); if (y1 >= ny_b) y1 = ny_b - 1;
        for (int by = y0; by <= y1; ++by)
            for (int bx = x0; bx <= x1; ++bx) {
                int c = by * nx_b + bx;
                sc->seg_idx[l][cur_s[l][c]++] = i;
            }
    }
    for (int l = 0; l < NL_FIXED; ++l) free(cur_s[l]);
    return sc;
}

EXPORT void free_locked_scene(LockedScene *sc) {
    if (!sc) return;
    free((void *)sc->pads);
    free((void *)sc->vias);
    free((void *)sc->segs);
    free(sc->pad_off);
    free(sc->pad_idx);
    free(sc->via_off);
    free(sc->via_idx);
    for (int l = 0; l < NL_FIXED; ++l) {
        free(sc->seg_off[l]);
        free(sc->seg_idx[l]);
    }
    free(sc);
}

/* Per-worker scratch buffer pool */
typedef struct {
    int32_t nl_nxy;
    uint32_t cur_stamp;
    uint32_t cur_dst_stamp;
    uint32_t *vstamp;
    uint32_t *cstamp;
    uint32_t *dst_stamp;
    double *gcost;
    int32_t *pidx;
    HeapNode *heap;
    int32_t heap_cap;
    int32_t *via_cache_nid;  /* last net_id checked at vi_xy (per worker) */
    uint8_t *via_cache_val;  /* 0=unknown, 1=ok, 2=blocked */
    uint32_t *via_cache_st;
    int32_t nxy;
} AStarScratch;

EXPORT AStarScratch *create_scratch(int32_t nx, int32_t ny, int32_t nl) {
    AStarScratch *s = (AStarScratch *)calloc(1, sizeof(AStarScratch));
    if (!s) return NULL;
    s->nxy = nx * ny;
    s->nl_nxy = nl * s->nxy;
    s->vstamp = (uint32_t *)calloc((size_t)s->nl_nxy, sizeof(uint32_t));
    s->cstamp = (uint32_t *)calloc((size_t)s->nl_nxy, sizeof(uint32_t));
    s->dst_stamp = (uint32_t *)calloc((size_t)s->nl_nxy, sizeof(uint32_t));
    s->gcost = (double *)malloc((size_t)s->nl_nxy * sizeof(double));
    s->pidx = (int32_t *)malloc((size_t)s->nl_nxy * sizeof(int32_t));
    s->heap_cap = 1 << 17; /* 131072 nodes, grows if needed */
    s->heap = (HeapNode *)malloc((size_t)s->heap_cap * sizeof(HeapNode));
    s->via_cache_nid = (int32_t *)calloc((size_t)s->nxy, sizeof(int32_t));
    s->via_cache_val = (uint8_t *)calloc((size_t)s->nxy, sizeof(uint8_t));
    s->via_cache_st = (uint32_t *)calloc((size_t)s->nxy, sizeof(uint32_t));
    if (!s->vstamp || !s->cstamp || !s->dst_stamp || !s->gcost || !s->pidx || !s->heap ||
        !s->via_cache_nid || !s->via_cache_val || !s->via_cache_st) {
        free(s->vstamp); free(s->cstamp); free(s->dst_stamp); free(s->gcost); free(s->pidx); free(s->heap);
        free(s->via_cache_nid); free(s->via_cache_val); free(s->via_cache_st);
        free(s);
        return NULL;
    }
    return s;
}

EXPORT void free_scratch(AStarScratch *s) {
    if (!s) return;
    free(s->vstamp);
    free(s->cstamp);
    free(s->dst_stamp);
    free(s->gcost);
    free(s->pidx);
    free(s->heap);
    free(s->via_cache_nid);
    free(s->via_cache_val);
    free(s->via_cache_st);
    free(s);
}

static inline void heap_push_c(AStarScratch *s, int32_t *hsize, float f, float g, int32_t node) {
    if (*hsize >= s->heap_cap) {
        int32_t ncap = s->heap_cap * 2;
        HeapNode *nh = (HeapNode *)realloc(s->heap, (size_t)ncap * sizeof(HeapNode));
        if (!nh) return;
        s->heap = nh;
        s->heap_cap = ncap;
    }
    int32_t idx = (*hsize)++;
    HeapNode *h = s->heap;
    while (idx > 0) {
        int32_t p = (idx - 1) >> 1;
        if (h[p].f <= f) break;
        h[idx] = h[p];
        idx = p;
    }
    h[idx].f = f;
    h[idx].g = g;
    h[idx].node = node;
}

static inline HeapNode heap_pop_c(HeapNode *h, int32_t *hsize) {
    HeapNode top = h[0];
    int32_t n = --(*hsize);
    if (n > 0) {
        HeapNode last = h[n];
        int32_t idx = 0;
        while (1) {
            int32_t c = (idx << 1) + 1;
            if (c >= n) break;
            if (c + 1 < n && h[c + 1].f < h[c].f) c++;
            if (last.f <= h[c].f) break;
            h[idx] = h[c];
            idx = c;
        }
        h[idx] = last;
    }
    return top;
}

typedef struct {
    int32_t nx, ny, nl;
    float grid;
    const int32_t *spn_narrow;
    const int32_t *spn_wide;
    const int32_t *svn;
    const int32_t *ln;
    const int32_t *lvn;
    const int32_t *dn;
    const uint16_t *dc;
    const int32_t *dvn;
    const uint16_t *dvc;
    const float *pf_hist;
    const float *pf_via_hist;
    const uint8_t *in6_mask;
    uint8_t *global_vcache; /* read/write when global_vcache_readonly == 0, else read-only! */
    const LockedScene *scene;
    PyViaOkCb strict_via_cb;
} SharedGrids;

typedef struct {
    int32_t net_id;
    int32_t sl, sx, sy;
    int32_t tl, tx, ty;
    int32_t allowed_mask;
    float pres_fac;
    float my_clr;
    float vdiam, vdrill;
    int32_t allow_sharing;
    int32_t stride;
    int32_t enforce_domain;
    int32_t max_exp;
    int32_t use_wide;
    int32_t is_aud;
    int32_t touches_u100;
    int32_t touches_bga;
    int32_t is_in6_pwr;
    const int32_t *extra_blocked;
    int32_t n_extra_blocked;
} AStarJob;

static int astar_pf_run_multi_core(
    const SharedGrids *g,
    AStarScratch *s,
    const AStarJob *j,
    const int32_t *src_arr,
    int32_t n_src,
    const int32_t *dst_arr,
    int32_t n_dst,
    int32_t *out_path, /* caller buffer of max_path ints (flat node ids) */
    int32_t max_path,
    int global_vcache_readonly
) {
    const int32_t NX = g->nx;
    const int32_t NY = g->ny;
    const int32_t NXY = NX * NY;
    const int32_t NL = g->nl;
    const float GRID = g->grid;

    const int32_t net_id = j->net_id;
    const int32_t sl = j->sl, sx = j->sx, sy = j->sy;
    const int32_t tl = j->tl, tx = j->tx, ty = j->ty;
    const int32_t allowed_mask = j->allowed_mask | (1 << sl) | (1 << tl);

    s->cur_stamp++;
    if (s->cur_stamp == 0) {
        memset(s->vstamp, 0, (size_t)s->nl_nxy * sizeof(uint32_t));
        memset(s->cstamp, 0, (size_t)s->nl_nxy * sizeof(uint32_t));
        memset(s->via_cache_st, 0, (size_t)s->nxy * sizeof(uint32_t));
        s->cur_stamp = 1;
    }
    const uint32_t stamp = s->cur_stamp;
    s->cur_dst_stamp++;
    if (s->cur_dst_stamp == 0) {
        memset(s->dst_stamp, 0, (size_t)s->nl_nxy * sizeof(uint32_t));
        s->cur_dst_stamp = 1;
    }
    const uint32_t d_stamp = s->cur_dst_stamp;

    uint32_t *vstamp = s->vstamp;
    uint32_t *cstamp = s->cstamp;
    uint32_t *dst_stamp = s->dst_stamp;
    double *gcost = s->gcost;
    int32_t *pidx = s->pidx;

    const int32_t *spn = j->use_wide ? g->spn_wide : g->spn_narrow;
    const int32_t *svn = g->svn;
    const int32_t *ln = g->ln;
    const int32_t *lvn = g->lvn;
    const int32_t *dn = g->dn;
    const uint16_t *dc = g->dc;
    const int32_t *dvn = g->dvn;
    const uint16_t *dvc = g->dvc;
    const float *pf_hist = g->pf_hist;
    const float *pf_via_hist = g->pf_via_hist;
    const uint8_t *in6_mask = g->in6_mask;
    uint8_t *global_vcache = g->global_vcache;

    const int32_t start_i = sl * NXY + sy * NX + sx;
    const int32_t goal_i = tl * NXY + ty * NX + tx;

    if (dst_arr && n_dst > 0) {
        for (int32_t k = 0; k < n_dst; ++k) {
            int32_t di = dst_arr[k];
            if (di >= 0 && di < s->nl_nxy) dst_stamp[di] = d_stamp;
        }
    } else {
        dst_stamp[goal_i] = d_stamp;
    }

    const int check_domain = j->enforce_domain && !j->is_aud;
    const int32_t bay_x0 = (int32_t)(60.0f / GRID);
    const int32_t bay_y0 = (int32_t)(70.0f / GRID);
    const int32_t u100_x1 = (int32_t)(81.5f / GRID);
    const int32_t u100_y1 = (int32_t)(87.0f / GRID);
    const int32_t u1_hx0 = (int32_t)(39.5f / GRID), u1_hx1 = (int32_t)(58.5f / GRID);
    const int32_t u1_hy0 = (int32_t)(64.5f / GRID), u1_hy1 = (int32_t)(83.5f / GRID);

    static const float lcx[NL_FIXED] = {1.60f, 1.00f, 3.20f, 1.15f, 2.80f};
    static const float lcy[NL_FIXED] = {1.60f, 3.20f, 1.00f, 2.80f, 1.15f};
    static const int dx_arr[4] = {1, -1, 0, 0};
    static const int dy_arr[4] = {0, 0, 1, -1};
    const double via_cost = 42.0;
    const int32_t stride = j->stride;
    const double wh = (stride >= 4) ? 2.40 : (j->allow_sharing ? 2.15 : ((stride >= 2) ? 2.00 : 1.65));
    const int32_t near_r = (stride >= 2) ? 12 : 4;
    const float pres_fac = j->pres_fac;
    const int allow_sharing = j->allow_sharing;

    int32_t hsize = 0;
    if (src_arr && n_src > 0) {
        for (int32_t k = 0; k < n_src; ++k) {
            int32_t si = src_arr[k];
            if (si < 0 || si >= s->nl_nxy) continue;
            if (dst_stamp[si] == d_stamp) {
                out_path[0] = si;
                return 1;
            }
            if (vstamp[si] == stamp) continue;
            vstamp[si] = stamp;
            gcost[si] = 0.0;
            pidx[si] = -1;
            int32_t srem = si % NXY;
            int32_t ssy = srem / NX, ssx = srem - ssy * NX;
            heap_push_c(s, &hsize, (float)(wh * (abs(tx - ssx) + abs(ty - ssy))), 0.0f, si);
        }
    } else {
        vstamp[start_i] = stamp;
        gcost[start_i] = 0.0;
        pidx[start_i] = -1;
        heap_push_c(s, &hsize, (float)(wh * (abs(tx - sx) + abs(ty - sy))), 0.0f, start_i);
    }
    int32_t expansions = 0;

    while (hsize > 0) {
        HeapNode top = heap_pop_c(s->heap, &hsize);
        int32_t cur = top.node;
        if (cstamp[cur] == stamp) continue;
        cstamp[cur] = stamp;

        if (dst_stamp[cur] == d_stamp) {
            int32_t len = 0;
            int32_t node = cur;
            while (node != -1) {
                if (len >= max_path) return -2; /* buffer too small */
                out_path[len++] = node;
                node = pidx[node];
            }
            /* Reverse in-place */
            for (int32_t a = 0, b = len - 1; a < b; ++a, --b) {
                int32_t tmp = out_path[a];
                out_path[a] = out_path[b];
                out_path[b] = tmp;
            }
            return len;
        }

        if (++expansions > j->max_exp) return 0;

        const double cg = gcost[cur];
        const int32_t l = cur / NXY;
        const int32_t rem = cur - l * NXY;
        const int32_t y = rem / NX;
        const int32_t x = rem - y * NX;
        const int32_t base_l = l * NXY;
        const float cx_cost = lcx[l], cy_cost = lcy[l];

        const int32_t st_step = (stride == 1 || cg == 0.0 ||
            abs(x - tx) + abs(y - ty) <= near_r ||
            abs(x - sx) + abs(y - sy) <= near_r) ? 1 : stride;

        for (int dir = 0; dir < 4; ++dir) {
            int32_t dx0 = dx_arr[dir], dy0 = dy_arr[dir];
            float step_c = (dx0 != 0) ? cx_cost : cy_cost;
            int32_t nx = x + dx0 * st_step;
            int32_t ny = y + dy0 * st_step;
            if (nx < 2 || nx >= NX - 2 || ny < 2 || ny >= NY - 2) continue;

            double dom_pen = 0.0;
            if ((l == 4 || check_domain) && !j->is_aud && nx >= bay_x0 && ny >= bay_y0) {
                if (!(j->touches_u100 && nx <= u100_x1 && ny <= u100_y1)) {
                    if (l == 4) continue;
                    dom_pen = 35.0;
                }
            }
            if (l == 4 && in6_mask[ny * NX + nx]) continue;
            if (!j->touches_bga && nx >= u1_hx0 && nx <= u1_hx1 && ny >= u1_hy0 && ny <= u1_hy1) {
                if ((abs(nx - sx) + abs(ny - sy) > 24) && (abs(nx - tx) + abs(ny - ty) > 24)) {
                    dom_pen += 35.0;
                }
            }

            int32_t ni = base_l + ny * NX + nx;
            double pen = 0.0;
            if (dst_stamp[ni] != d_stamp) {
                int blocked = 0;
                for (int32_t eb = 0; eb < j->n_extra_blocked; ++eb) {
                    if (j->extra_blocked[eb] == ni) { blocked = 1; break; }
                }
                if (blocked) continue;
                int32_t st = spn[ni];
                if (st != 0 && st != net_id) continue;
                int32_t lk = ln[ni];
                if (lk != 0 && lk != net_id) continue;
                if (j->my_clr > 0.20f && cg > 8.0) {
                    const int32_t h_offs[4][2] = {{2,0},{-2,0},{0,2},{0,-2}};
                    int clr_blk = 0;
                    for (int hi = 0; hi < 4; ++hi) {
                        int hx2 = nx + h_offs[hi][0], hy2 = ny + h_offs[hi][1];
                        if (hx2 >= 0 && hx2 < NX && hy2 >= 0 && hy2 < NY) {
                            int32_t hi2 = base_l + hy2 * NX + hx2;
                            if ((spn[hi2] != 0 && spn[hi2] != net_id) || (ln[hi2] != 0 && ln[hi2] != net_id)) {
                                clr_blk = 1; break;
                            }
                        }
                    }
                    if (clr_blk) continue;
                }

                pen = (double)pf_hist[ni] + dom_pen;
                int32_t d = dn[ni];
                if (d != 0 && d != net_id) {
                    if (!allow_sharing) continue;
                    pen += (double)pres_fac * (1.0 + (double)dc[ni]);
                } else if (d == net_id) {
                    pen -= 0.15;
                }

                if (st_step > 1) {
                    int mid_ok = 1;
                    for (int32_t k_m = 1; k_m < st_step; ++k_m) {
                        int32_t mx_k = x + dx0 * k_m;
                        int32_t my_k = y + dy0 * k_m;
                        if (l == 4 && in6_mask[my_k * NX + mx_k]) { mid_ok = 0; break; }
                        int32_t mi = base_l + my_k * NX + mx_k;
                        int32_t sm = spn[mi];
                        int32_t lm = ln[mi];
                        if ((sm != 0 && sm != net_id) || (lm != 0 && lm != net_id)) { mid_ok = 0; break; }
                        int32_t dm = dn[mi];
                        if (dm != 0 && dm != net_id) {
                            if (!allow_sharing) { mid_ok = 0; break; }
                            pen += (double)pres_fac * (1.0 + (double)dc[mi]);
                        }
                    }
                    if (!mid_ok) continue;
                }
            }

            double ng = cg + (double)step_c * (double)st_step + pen;
            if (ng < cg + 0.1) ng = cg + 0.1;
            if (vstamp[ni] != stamp || ng + 1e-6 < gcost[ni]) {
                vstamp[ni] = stamp;
                gcost[ni] = ng;
                pidx[ni] = cur;
                double h = (double)(abs(tx - nx) + abs(ty - ny)) + (l == tl ? 0.0 : via_cost);
                heap_push_c(s, &hsize, (float)(ng + wh * h), (float)ng, ni);
            }
        }

        /* Via transitions */
        if (stride >= 2 || (((x + y) & 1) == 0) || cg == 0.0 ||
            (abs(x - sx) + abs(y - sy) <= 4) || (abs(x - tx) + abs(y - ty) <= 4)) {
            if (src_arr || ((x != sx || y != sy) && (x != tx || y != ty))) {
                int32_t vi_xy = y * NX + x;
                int32_t sv = svn[vi_xy];
                int32_t lv = lvn[vi_xy];
                if ((sv == 0 || sv == net_id) && (lv == 0 || lv == net_id)) {
                    int layer_blk = 0;
                    for (int kl = 0; kl < NL; ++kl) {
                        int32_t li = kl * NXY + vi_xy;
                        int32_t sk = spn[li], lkk = ln[li];
                        if ((sk != 0 && sk != net_id) || (lkk != 0 && lkk != net_id)) {
                            layer_blk = 1; break;
                        }
                    }
                    if (layer_blk) continue;

                    int32_t dv = dvn[vi_xy];
                    int dv_conflict = (dv != 0 && !(dv == net_id && lv == net_id && dvc[vi_xy] <= 1));
                    if (allow_sharing || !dv_conflict) {
                        int via_ok = 0;
                        if (allow_sharing && g->scene) {
                            if (global_vcache && global_vcache[vi_xy] == 1) {
                                via_ok = 1;
                            } else if (s->via_cache_st[vi_xy] == stamp) {
                                via_ok = (s->via_cache_val[vi_xy] == 1);
                            } else {
                                float vx_mm = x * GRID, vy_mm = y * GRID;
                                if (global_vcache && !global_vcache_readonly && global_vcache[vi_xy] == 0) {
                                    if (exact_via_ok_locked_c(g->scene, vx_mm, vy_mm, j->vdiam, j->vdrill, -999, j->my_clr)) {
                                        global_vcache[vi_xy] = 1;
                                        via_ok = 1;
                                    } else {
                                        global_vcache[vi_xy] = 2;
                                        via_ok = exact_via_ok_locked_c(g->scene, vx_mm, vy_mm, j->vdiam, j->vdrill, net_id, j->my_clr);
                                    }
                                } else {
                                    via_ok = exact_via_ok_locked_c(g->scene, vx_mm, vy_mm, j->vdiam, j->vdrill, net_id, j->my_clr);
                                }
                                s->via_cache_st[vi_xy] = stamp;
                                s->via_cache_val[vi_xy] = via_ok ? 1 : 2;
                            }
                        } else if (g->strict_via_cb) {
                            if (s->via_cache_st[vi_xy] == stamp) {
                                via_ok = (s->via_cache_val[vi_xy] == 1);
                            } else {
                                via_ok = g->strict_via_cb(x, y, net_id);
                                s->via_cache_st[vi_xy] = stamp;
                                s->via_cache_val[vi_xy] = via_ok ? 1 : 2;
                            }
                        } else if (g->scene) {
                            if (s->via_cache_st[vi_xy] == stamp) {
                                via_ok = (s->via_cache_val[vi_xy] == 1);
                            } else {
                                int ok_c = (global_vcache && global_vcache[vi_xy] == 1)
                                    ? 1
                                    : exact_via_ok_locked_c(g->scene, x * GRID, y * GRID, j->vdiam, j->vdrill, net_id, j->my_clr);
                                if (ok_c && dv_conflict) ok_c = 0;
                                if (ok_c) {
                                    static const int32_t offs9[9][2] = {
                                        {0,0},{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}
                                    };
                                    for (int oi = 0; oi < 9 && ok_c; ++oi) {
                                        int nx2 = x + offs9[oi][0], ny2 = y + offs9[oi][1];
                                        if (nx2 < 0 || nx2 >= NX || ny2 < 0 || ny2 >= NY) { ok_c = 0; break; }
                                        int32_t nxy2 = ny2 * NX + nx2;
                                        if (oi > 0 && oi <= 4 && j->my_clr > 0.20f) {
                                            int32_t dvn2 = dvn[nxy2];
                                            if (dvn2 != 0 && dvn2 != net_id) { ok_c = 0; break; }
                                        }
                                        for (int kl = 0; kl < NL; ++kl) {
                                            int32_t dn2 = dn[kl * NXY + nxy2];
                                            if (dn2 != 0 && dn2 != net_id) { ok_c = 0; break; }
                                        }
                                    }
                                }
                                via_ok = ok_c;
                                s->via_cache_st[vi_xy] = stamp;
                                s->via_cache_val[vi_xy] = via_ok ? 1 : 2;
                            }
                        }
                        if (!via_ok) continue;

                        static const int32_t offs9_p[9][2] = {
                            {0,0},{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}
                        };
                        static const double offs9_w[9] = {2.5, 1.8, 1.8, 1.8, 1.8, 1.2, 1.2, 1.2, 1.2};
                        double v_pen = via_cost + (double)pf_via_hist[vi_xy];
                        if (dv_conflict) {
                            v_pen += (double)pres_fac * 3.5 * (1.0 + (double)dvc[vi_xy]);
                        }
                        for (int oi = 0; oi < 9; ++oi) {
                            int nx2 = x + offs9_p[oi][0], ny2 = y + offs9_p[oi][1];
                            if (nx2 < 0 || nx2 >= NX || ny2 < 0 || ny2 >= NY) continue;
                            int32_t nxy2 = ny2 * NX + nx2;
                            double ow = offs9_w[oi];
                            for (int k_l = 0; k_l < NL; ++k_l) {
                                int32_t idx_k = k_l * NXY + nxy2;
                                int32_t dk = dn[idx_k];
                                if (dk != 0 && dk != net_id) {
                                    v_pen += (double)pres_fac * ow * (1.0 + (double)dc[idx_k]);
                                }
                            }
                        }
                        for (int nl = 0; nl < NL; ++nl) {
                            if (nl == l || !(allowed_mask & (1 << nl))) continue;
                            if (nl == 4 && (j->is_in6_pwr || in6_mask[vi_xy] ||
                                (!j->is_aud && x >= bay_x0 && y >= bay_y0 && !(j->touches_u100 && x <= u100_x1 && y <= u100_y1)))) {
                                continue;
                            }
                            int32_t ni = nl * NXY + vi_xy;
                            int32_t d_nl = dn[ni];
                            if (dst_stamp[ni] != d_stamp && !allow_sharing && d_nl != 0 && d_nl != net_id) continue;
                            double ng = cg + v_pen + (double)pf_hist[ni];
                            if (vstamp[ni] != stamp || ng + 1e-6 < gcost[ni]) {
                                vstamp[ni] = stamp;
                                gcost[ni] = ng;
                                pidx[ni] = cur;
                                double h = (double)(abs(tx - x) + abs(ty - y)) + (nl == tl ? 0.0 : via_cost);
                                heap_push_c(s, &hsize, (float)(ng + wh * h), (float)ng, ni);
                            }
                        }
                    }
                }
            }
        }
    }
    return 0;
}

static int astar_pf_run_core(
    const SharedGrids *g,
    AStarScratch *s,
    const AStarJob *j,
    int32_t *out_path, /* caller buffer of max_path ints (flat node ids) */
    int32_t max_path,
    int global_vcache_readonly
) {
    return astar_pf_run_multi_core(g, s, j, NULL, 0, NULL, 0, out_path, max_path, global_vcache_readonly);
}

EXPORT int32_t astar_pf_multi_c(
    const SharedGrids *g,
    AStarScratch *s,
    const AStarJob *j,
    const int32_t *src_arr,
    int32_t n_src,
    const int32_t *dst_arr,
    int32_t n_dst,
    int32_t *out_path,
    int32_t max_path
) {
    return astar_pf_run_multi_core(g, s, j, src_arr, n_src, dst_arr, n_dst, out_path, max_path, 0);
}

EXPORT int32_t astar_pf_single_c(
    const SharedGrids *g,
    AStarScratch *s,
    const AStarJob *j,
    int32_t *out_path,
    int32_t max_path
) {
    return astar_pf_run_core(g, s, j, out_path, max_path, 0);
}

/* Pre-populate global_vcache in parallel across threads before PathFinder starts! */
typedef struct {
    const LockedScene *scene;
    uint8_t *vcache;
    int32_t nx, ny;
    float grid, vdiam, vdrill, clr;
    int32_t y_start, y_end;
} VCacheTask;

#ifdef _WIN32
static unsigned __stdcall vcache_worker(void *arg) {
    VCacheTask *t = (VCacheTask *)arg;
    for (int32_t y = t->y_start; y < t->y_end; ++y) {
        if (y < 2 || y >= t->ny - 2) {
            for (int32_t x = 0; x < t->nx; ++x) t->vcache[y * t->nx + x] = 2;
            continue;
        }
        float vy = y * t->grid;
        int32_t row = y * t->nx;
        for (int32_t x = 0; x < t->nx; ++x) {
            if (x < 2 || x >= t->nx - 2) {
                t->vcache[row + x] = 2;
            } else {
                t->vcache[row + x] = exact_via_ok_locked_c(t->scene, x * t->grid, vy, t->vdiam, t->vdrill, -999, t->clr) ? 1 : 2;
            }
        }
    }
    return 0;
}
#endif

EXPORT void precompute_global_vcache_parallel(
    const LockedScene *scene,
    uint8_t *vcache,
    int32_t nx, int32_t ny,
    float grid, float vdiam, float vdrill, float clr,
    int32_t n_threads
) {
#ifdef _WIN32
    if (n_threads < 1) n_threads = 1;
    if (n_threads > 24) n_threads = 24;
    VCacheTask tasks[24];
    HANDLE ths[24];
    int32_t chunk = (ny + n_threads - 1) / n_threads;
    int active = 0;
    for (int i = 0; i < n_threads; ++i) {
        int32_t ys = i * chunk;
        int32_t ye = ys + chunk;
        if (ye > ny) ye = ny;
        if (ys >= ye) break;
        tasks[i].scene = scene; tasks[i].vcache = vcache;
        tasks[i].nx = nx; tasks[i].ny = ny; tasks[i].grid = grid;
        tasks[i].vdiam = vdiam; tasks[i].vdrill = vdrill; tasks[i].clr = clr;
        tasks[i].y_start = ys; tasks[i].y_end = ye;
        ths[active] = (HANDLE)_beginthreadex(NULL, 0, vcache_worker, &tasks[i], 0, NULL);
        if (ths[active]) active++;
        else vcache_worker(&tasks[i]);
    }
    if (active > 0) WaitForMultipleObjects((DWORD)active, ths, TRUE, INFINITE);
    for (int i = 0; i < active; ++i) CloseHandle(ths[i]);
#else
    (void)n_threads;
    for (int32_t y = 0; y < ny; ++y)
        for (int32_t x = 0; x < nx; ++x)
            vcache[y * nx + x] = exact_via_ok_locked_c(scene, x * grid, y * grid, vdiam, vdrill, -999, clr) ? 1 : 2;
#endif
}

/* Multithreaded batch A* solver for disjoint/wave edges in allow_sharing mode */
typedef struct {
    const SharedGrids *g;
    AStarScratch *scratch;
    const AStarJob *jobs;
    int32_t job_start;
    int32_t job_end;
    int32_t *out_paths;   /* stride max_path per job */
    int32_t *out_lens;    /* 1 int per job */
    int32_t max_path;
} BatchWorkerArg;

#ifdef _WIN32
static unsigned __stdcall batch_worker_fn(void *arg) {
    BatchWorkerArg *w = (BatchWorkerArg *)arg;
    for (int32_t k = w->job_start; k < w->job_end; ++k) {
        w->out_lens[k] = astar_pf_run_core(
            w->g, w->scratch, &w->jobs[k],
            w->out_paths + (size_t)k * (size_t)w->max_path,
            w->max_path, 1 /* readonly global_vcache */
        );
    }
    return 0;
}
#endif

EXPORT int32_t astar_pf_batch_parallel(
    const SharedGrids *g,
    AStarScratch **scratches,
    int32_t n_threads,
    const AStarJob *jobs,
    int32_t n_jobs,
    int32_t *out_paths,
    int32_t *out_lens,
    int32_t max_path
) {
    if (n_jobs <= 0) return 0;
#ifdef _WIN32
    if (n_threads < 1) n_threads = 1;
    if (n_threads > n_jobs) n_threads = n_jobs;
    if (n_threads > 16) n_threads = 16;
    if (n_threads == 1) {
        BatchWorkerArg a = {g, scratches[0], jobs, 0, n_jobs, out_paths, out_lens, max_path};
        batch_worker_fn(&a);
        return n_jobs;
    }
    BatchWorkerArg args[16];
    HANDLE ths[16];
    int32_t chunk = (n_jobs + n_threads - 1) / n_threads;
    int active = 0;
    for (int t = 0; t < n_threads; ++t) {
        int32_t js = t * chunk;
        int32_t je = js + chunk;
        if (je > n_jobs) je = n_jobs;
        if (js >= je) break;
        args[active].g = g;
        args[active].scratch = scratches[active];
        args[active].jobs = jobs;
        args[active].job_start = js;
        args[active].job_end = je;
        args[active].out_paths = out_paths;
        args[active].out_lens = out_lens;
        args[active].max_path = max_path;
        ths[active] = (HANDLE)_beginthreadex(NULL, 0, batch_worker_fn, &args[active], 0, NULL);
        if (!ths[active]) {
            batch_worker_fn(&args[active]);
        } else {
            active++;
        }
    }
    if (active > 0) WaitForMultipleObjects((DWORD)active, ths, TRUE, INFINITE);
    for (int i = 0; i < active; ++i) CloseHandle(ths[i]);
    return n_jobs;
#else
    (void)n_threads;
    for (int32_t k = 0; k < n_jobs; ++k) {
        out_lens[k] = astar_pf_run_core(g, scratches[0], &jobs[k], out_paths + (size_t)k * max_path, max_path, 1);
    }
    return n_jobs;
#endif
}

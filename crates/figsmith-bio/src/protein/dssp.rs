//! Pure-Rust Kabsch–Sander (1983) DSSP-lite backbone hydrogen-bond secondary
//! structure assignment.
//!
//! Computes electrostatic H-bond energies:
//! `E = 0.084 * (1/r_ON + 1/r_CH - 1/r_OH - 1/r_CN) * 332.0 kcal/mol <= -0.5`
//! using inferred amide hydrogen positions `H_i = N_i - 1.01 * unit(O_{i-1} - C_{i-1})`.
//! Identifies alpha-helices (consecutive 4-turns), 3_10 helices (consecutive 3-turns),
//! and parallel / antiparallel beta-strands (bridges and ladders) whenever header
//! `HELIX`/`SHEET` records are absent (e.g. AlphaFold mmCIF files).

use std::collections::HashMap;

use super::parser::{PolymerKind, SecondaryStructure, Structure};

/// Kabsch–Sander electrostatic coupling constant `q1 * q2 * f = 0.084 * 332.0` kcal·Å/mol.
pub const DSSP_COUPLING: f64 = 0.084 * 332.0;

/// Kabsch–Sander H-bond energy threshold (kcal/mol).
pub const HBOND_ENERGY_CUTOFF: f64 = -0.5;

/// Standard amide N-H bond length (Angstroms) used by Kabsch–Sander / mkdssp.
const NH_BOND_LENGTH: f64 = 1.00;

/// Maximum `C_{i-1} - N_i` distance (Angstroms) for a covalent peptide bond.
const MAX_PEPTIDE_BOND: f64 = 2.5;

/// Spatial cell size (Angstroms) for O(N) H-bond neighbor lookup.
const GRID_CELL_ANGSTROM: f64 = 6.0;

/// Maximum coordinate magnitude eligible for spatial grid hashing (Angstroms).
const MAX_GRID_COORD: f64 = 1e7;

#[inline]
fn coord_in_grid_range(p: [f64; 3]) -> bool {
    p.iter().all(|v| v.is_finite() && v.abs() <= MAX_GRID_COORD)
}

#[inline]
fn clamp_grid_idx(v: f64) -> i32 {
    v.floor()
        .clamp((i32::MIN + 2) as f64, (i32::MAX - 2) as f64) as i32
}

#[inline]
fn dist(a: [f64; 3], b: [f64; 3]) -> f64 {
    let dx = a[0] - b[0];
    let dy = a[1] - b[1];
    let dz = a[2] - b[2];
    let m = dx.abs().max(dy.abs()).max(dz.abs());
    if m == 0.0 {
        return 0.0;
    }
    if !m.is_finite() {
        return f64::INFINITY;
    }
    let sx = dx / m;
    let sy = dy / m;
    let sz = dz / m;
    m * (sx * sx + sy * sy + sz * sz).sqrt()
}

/// Compute the Kabsch–Sander backbone H-bond energy (kcal/mol) between
/// carbonyl acceptor `(c, o)` and amide donor `(n, h)`.
/// Returns `None` if any interatomic distance is degenerate (`< 0.5 Å`).
#[inline]
pub fn hbond_energy(c: [f64; 3], o: [f64; 3], n: [f64; 3], h: [f64; 3]) -> Option<f64> {
    let r_on = dist(o, n);
    let r_ch = dist(c, h);
    let r_oh = dist(o, h);
    let r_cn = dist(c, n);
    if r_on < 0.5 || r_ch < 0.5 || r_oh < 0.5 || r_cn < 0.5 {
        return None;
    }
    let e = DSSP_COUPLING * (1.0 / r_on + 1.0 / r_ch - 1.0 / r_oh - 1.0 / r_cn);
    if e.is_finite() {
        Some(e)
    } else {
        None
    }
}

/// Assign secondary structure to `structure.residues` in-place via Kabsch–Sander
/// DSSP-lite hydrogen-bond patterns.
pub fn assign_dssp(structure: &mut Structure) {
    let n_res = structure.residues.len();
    if n_res < 3 {
        for r in &mut structure.residues {
            r.ss = SecondaryStructure::Coil;
        }
        return;
    }

    // 1. Determine covalent peptide connectivity: `bonded_prev[i]` is true iff
    // protein residue `i` is covalently bonded to `i - 1` on the same chain.
    let mut bonded_prev = vec![false; n_res];
    for i in 1..n_res {
        let prev = &structure.residues[i - 1];
        let curr = &structure.residues[i];
        if prev.chain_idx == curr.chain_idx
            && prev.polymer_kind == PolymerKind::Protein
            && curr.polymer_kind == PolymerKind::Protein
        {
            if let (Some(c_prev), Some(n_curr)) = (prev.c, curr.n) {
                if dist(c_prev, n_curr) <= MAX_PEPTIDE_BOND {
                    bonded_prev[i] = true;
                }
            }
        }
    }

    // 2. Infer amide H positions using Kabsch–Sander rule:
    //    H_i = N_i - 1.00 * unit(O_{i-1} - C_{i-1})  (proline cannot donate).
    let mut inferred_h: Vec<Option<[f64; 3]>> = vec![None; n_res];
    for i in 0..n_res {
        let curr = &structure.residues[i];
        if curr.polymer_kind != PolymerKind::Protein || curr.is_proline {
            continue;
        }
        let Some(n_pos) = curr.n else {
            continue;
        };
        if bonded_prev[i] {
            let prev = &structure.residues[i - 1];
            if let (Some(c_prev), Some(o_prev)) = (prev.c, prev.o) {
                let co = [
                    o_prev[0] - c_prev[0],
                    o_prev[1] - c_prev[1],
                    o_prev[2] - c_prev[2],
                ];
                let len = (co[0] * co[0] + co[1] * co[1] + co[2] * co[2]).sqrt();
                if len > 0.5 {
                    let inv = NH_BOND_LENGTH / len;
                    inferred_h[i] = Some([
                        n_pos[0] - co[0] * inv,
                        n_pos[1] - co[1] * inv,
                        n_pos[2] - co[2] * inv,
                    ]);
                    continue;
                }
            }
        }
        // Fallback to explicit amide H if present in structure
        if let Some(h_pos) = curr.h {
            let d = dist(n_pos, h_pos);
            if (0.7..=1.3).contains(&d) {
                inferred_h[i] = Some(h_pos);
            }
        }
    }

    // 3. Spatial hash grid of protein carbonyl acceptors `(c, o)` keyed by O position.
    let mut grid: HashMap<(i32, i32, i32), Vec<usize>> = HashMap::with_capacity(n_res);
    let cell_of = |p: [f64; 3]| -> (i32, i32, i32) {
        (
            clamp_grid_idx(p[0] / GRID_CELL_ANGSTROM),
            clamp_grid_idx(p[1] / GRID_CELL_ANGSTROM),
            clamp_grid_idx(p[2] / GRID_CELL_ANGSTROM),
        )
    };
    for (j, res) in structure.residues.iter().enumerate() {
        if res.polymer_kind == PolymerKind::Protein && res.c.is_some() {
            if let Some(o_pos) = res.o {
                if coord_in_grid_range(o_pos) {
                    grid.entry(cell_of(o_pos)).or_default().push(j);
                }
            }
        }
    }

    // 4. Find up to 2 strongest H-bond acceptors per donor AND up to 2 strongest donors
    //    per acceptor (standard Kabsch–Sander mutual top-2 cap).
    let mut donor_acceptors: Vec<[(Option<usize>, f64); 2]> = vec![[(None, 0.0); 2]; n_res];
    let mut acceptor_donors: Vec<[(Option<usize>, f64); 2]> = vec![[(None, 0.0); 2]; n_res];
    for i in 0..n_res {
        if structure.residues[i].polymer_kind != PolymerKind::Protein {
            continue;
        }
        let (Some(n_pos), Some(h_pos)) = (structure.residues[i].n, inferred_h[i]) else {
            continue;
        };
        if !coord_in_grid_range(n_pos) || !coord_in_grid_range(h_pos) {
            continue;
        }
        let (gx, gy, gz) = cell_of(n_pos);
        let chain_i = structure.residues[i].chain_idx;

        for dx in -1..=1 {
            for dy in -1..=1 {
                for dz in -1..=1 {
                    let Some(bucket) = grid.get(&(
                        gx.saturating_add(dx),
                        gy.saturating_add(dy),
                        gz.saturating_add(dz),
                    )) else {
                        continue;
                    };
                    for &j in bucket {
                        if i == j {
                            continue;
                        }
                        if structure.residues[j].chain_idx == chain_i
                            && i.abs_diff(j) < 2
                        {
                            continue;
                        }
                        let (Some(c_pos), Some(o_pos)) =
                            (structure.residues[j].c, structure.residues[j].o)
                        else {
                            continue;
                        };
                        if dist(o_pos, n_pos) > 5.2 {
                            continue;
                        }
                        if let Some(e) = hbond_energy(c_pos, o_pos, n_pos, h_pos) {
                            if e <= HBOND_ENERGY_CUTOFF {
                                let d_slots = &mut donor_acceptors[i];
                                if d_slots[0].0.is_none() || e < d_slots[0].1 {
                                    d_slots[1] = d_slots[0];
                                    d_slots[0] = (Some(j), e);
                                } else if d_slots[1].0.is_none() || e < d_slots[1].1 {
                                    d_slots[1] = (Some(j), e);
                                }

                                let a_slots = &mut acceptor_donors[j];
                                if a_slots[0].0.is_none() || e < a_slots[0].1 {
                                    a_slots[1] = a_slots[0];
                                    a_slots[0] = (Some(i), e);
                                } else if a_slots[1].0.is_none() || e < a_slots[1].1 {
                                    a_slots[1] = (Some(i), e);
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Helper: `has_hb(acc, don)` is true iff `CO(acc) -> NH(don)` is in the mutual top-2 H-bonds.
    let has_hb = |acc: usize, don: usize| -> bool {
        let d_slots = &donor_acceptors[don];
        let a_slots = &acceptor_donors[acc];
        (d_slots[0].0 == Some(acc) || d_slots[1].0 == Some(acc))
            && (a_slots[0].0 == Some(don) || a_slots[1].0 == Some(don))
    };

    // Helper: contiguous covalent span `[lo..=hi]` on same chain.
    let is_contiguous = |lo: usize, hi: usize| -> bool {
        if hi >= n_res || lo > hi {
            return false;
        }
        bonded_prev[(lo + 1)..=hi].iter().all(|&b| b)
    };

    // 5. Detect 3-turns, 4-turns, and 5-turns (pi-helices).
    let mut turn3 = vec![false; n_res];
    let mut turn4 = vec![false; n_res];
    let mut turn5 = vec![false; n_res];
    for j in 0..n_res {
        if j + 3 < n_res && is_contiguous(j, j + 3) && has_hb(j, j + 3) {
            turn3[j] = true;
        }
        if j + 4 < n_res && is_contiguous(j, j + 4) && has_hb(j, j + 4) {
            turn4[j] = true;
        }
        if j + 5 < n_res && is_contiguous(j, j + 5) && has_hb(j, j + 5) {
            turn5[j] = true;
        }
    }

    // 6. Detect parallel and antiparallel beta-bridges with per-pattern contiguity so
    //    N/C-terminal and break-adjacent antiparallel/parallel bridges are preserved.
    let mut parallel_bridges: Vec<Vec<usize>> = vec![Vec::new(); n_res];
    let mut antiparallel_bridges: Vec<Vec<usize>> = vec![Vec::new(); n_res];

    let mut candidate_pairs: Vec<(usize, usize)> = Vec::new();
    for (don, slots) in donor_acceptors.iter().enumerate() {
        for &(acc_opt, _) in slots {
            let Some(acc) = acc_opt else { continue };
            if !has_hb(acc, don) {
                continue;
            }
            // Potential antiparallel Case A1: (acc, don)
            candidate_pairs.push(if acc < don { (acc, don) } else { (don, acc) });
            // Potential antiparallel Case A2: (acc + 1, don - 1)
            if acc + 1 < n_res && don >= 1 {
                let a = acc + 1;
                let b = don - 1;
                candidate_pairs.push(if a < b { (a, b) } else { (b, a) });
            }
            // Potential parallel Case P1/P2: (acc + 1, don) and (acc, don - 1)
            if acc + 1 < n_res {
                let a = acc + 1;
                let b = don;
                candidate_pairs.push(if a < b { (a, b) } else { (b, a) });
            }
            if don >= 1 {
                let a = acc;
                let b = don - 1;
                candidate_pairs.push(if a < b { (a, b) } else { (b, a) });
            }
        }
    }
    candidate_pairs.sort_unstable();
    candidate_pairs.dedup();

    for (i, j) in candidate_pairs {
        if i == j {
            continue;
        }
        if structure.residues[i].polymer_kind != PolymerKind::Protein
            || structure.residues[j].polymer_kind != PolymerKind::Protein
        {
            continue;
        }
        let same_chain = structure.residues[i].chain_idx == structure.residues[j].chain_idx;
        if same_chain && j.abs_diff(i) < 3 {
            continue;
        }

        let i_contig = i >= 1 && i + 1 < n_res && is_contiguous(i - 1, i + 1);
        let j_contig = j >= 1 && j + 1 < n_res && is_contiguous(j - 1, j + 1);

        // Parallel bridge:
        //   P1: hb(j-1, i) && hb(i, j+1)  (requires j-1..j+1 contiguous)
        //   P2: hb(i-1, j) && hb(j, i+1)  (requires i-1..i+1 contiguous)
        let is_par = (j_contig && has_hb(j - 1, i) && has_hb(i, j + 1))
            || (i_contig && has_hb(i - 1, j) && has_hb(j, i + 1));
        if is_par {
            parallel_bridges[i].push(j);
            parallel_bridges[j].push(i);
        }

        // Antiparallel bridge:
        //   A1: hb(i, j) && hb(j, i)  (valid even at termini or next to chain breaks!)
        //   A2: hb(i-1, j+1) && hb(j-1, i+1)  (requires both i-1..i+1 and j-1..j+1 contiguous)
        let is_anti = (has_hb(i, j) && has_hb(j, i))
            || (i_contig && j_contig && has_hb(i - 1, j + 1) && has_hb(j - 1, i + 1));
        if is_anti {
            antiparallel_bridges[i].push(j);
            antiparallel_bridges[j].push(i);
        }
    }

    // 7. Promote bridges into beta-ladders (extended strands, length >= 2), implementing the
    //    full Kabsch–Sander wide beta-bulge criterion:
    //    ((di <= 2 && dj <= 5) || (dj <= 2 && di <= 5)) && !(di == 2 && dj == 2),
    //    with covalent contiguity strictly enforced on both strands.
    let mut is_strand = vec![false; n_res];
    for i in 0..n_res {
        let i_max = (i + 5).min(n_res - 1);

        // Parallel ladders & wide bulges: (i, j) linked to (i2, j2) with i2 > i, j2 > j
        for &j in &parallel_bridges[i] {
            for (i2, bridges_i2) in parallel_bridges
                .iter()
                .enumerate()
                .take(i_max + 1)
                .skip(i + 1)
            {
                if !is_contiguous(i, i2) {
                    break;
                }
                let di = i2 - i;
                for &j2 in bridges_i2 {
                    if j2 <= j {
                        continue;
                    }
                    let dj = j2 - j;
                    if ((di <= 2 && dj <= 5) || (dj <= 2 && di <= 5))
                        && !(di == 2 && dj == 2)
                        && is_contiguous(j, j2)
                    {
                        for item in is_strand.iter_mut().take(i2 + 1).skip(i) {
                            *item = true;
                        }
                        for item in is_strand.iter_mut().take(j2 + 1).skip(j) {
                            *item = true;
                        }
                    }
                }
            }
        }

        // Antiparallel ladders & wide bulges: (i, j) linked to (i2, j2) with i2 > i, j2 < j
        for &j in &antiparallel_bridges[i] {
            for (i2, bridges_i2) in antiparallel_bridges
                .iter()
                .enumerate()
                .take(i_max + 1)
                .skip(i + 1)
            {
                if !is_contiguous(i, i2) {
                    break;
                }
                let di = i2 - i;
                for &j2 in bridges_i2 {
                    if j2 >= j {
                        continue;
                    }
                    let dj = j - j2;
                    if ((di <= 2 && dj <= 5) || (dj <= 2 && di <= 5))
                        && !(di == 2 && dj == 2)
                        && is_contiguous(j2, j)
                    {
                        for item in is_strand.iter_mut().take(i2 + 1).skip(i) {
                            *item = true;
                        }
                        for item in is_strand.iter_mut().take(j + 1).skip(j2) {
                            *item = true;
                        }
                    }
                }
            }
        }
    }

    // 8. Final assignment in strict mkdssp precedence order (AlphaHelix / PiHelix > BetaStrand
    //    > Helix310 > Coil), guaranteeing zero biologically invalid <3-residue 3_10 stubs.
    let mut ss = vec![SecondaryStructure::Coil; n_res];

    // Alpha helix: two consecutive 4-turns at j-1 and j -> j..=j+3
    for j in 1..n_res {
        if turn4[j - 1] && turn4[j] && j + 3 < n_res && is_contiguous(j - 1, j + 4) {
            for item in ss.iter_mut().take(j + 4).skip(j) {
                *item = SecondaryStructure::AlphaHelix;
            }
        }
    }

    // Pi helix (DSSP 2.0): two consecutive 5-turns at j-1 and j -> j..=j+4
    // (overrides Coil or AlphaHelix core, never BetaStrand)
    for j in 1..n_res {
        if turn5[j - 1] && turn5[j] && j + 4 < n_res && is_contiguous(j - 1, j + 5) {
            let can_assign = ss[j..=(j + 4)]
                .iter()
                .all(|&s| matches!(s, SecondaryStructure::Coil | SecondaryStructure::AlphaHelix | SecondaryStructure::PiHelix));
            if can_assign {
                for item in ss.iter_mut().take(j + 5).skip(j) {
                    *item = SecondaryStructure::PiHelix;
                }
            }
        }
    }

    // Beta strands fill unassigned Coil residues
    for i in 0..n_res {
        if is_strand[i] && ss[i] == SecondaryStructure::Coil {
            ss[i] = SecondaryStructure::BetaStrand;
        }
    }

    // 3_10 helix: two consecutive 3-turns at j-1 and j -> j..=j+2 ONLY when all 3 core
    // residues are still Coil (or already Helix310), preventing invalid 1- or 2-residue stubs.
    for j in 1..n_res {
        if turn3[j - 1] && turn3[j] && j + 2 < n_res && is_contiguous(j - 1, j + 3) {
            let all_free = ss[j..=(j + 2)]
                .iter()
                .all(|&s| matches!(s, SecondaryStructure::Coil | SecondaryStructure::Helix310));
            if all_free {
                for item in ss.iter_mut().take(j + 3).skip(j) {
                    *item = SecondaryStructure::Helix310;
                }
            }
        }
    }

    for (res, assigned) in structure.residues.iter_mut().zip(ss) {
        if res.polymer_kind == PolymerKind::Protein {
            res.ss = assigned;
        } else {
            res.ss = SecondaryStructure::Coil;
        }
    }
}

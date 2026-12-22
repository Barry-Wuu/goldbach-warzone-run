import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28190
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28191
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28192
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28193
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28194
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28195
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28196
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28197
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28198
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28199
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28200
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28201
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28202
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28203
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28204
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28205
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28206
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28207
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28208
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28209
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28210
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28211
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28212
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28213
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28214

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53993500 <= b) (hhi : b < 53994000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53993520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28190 b hb (by omega) hk0
  by_cases hk1 : b < 53993540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28191 b hb (by omega) hk1
  by_cases hk2 : b < 53993560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28192 b hb (by omega) hk2
  by_cases hk3 : b < 53993580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28193 b hb (by omega) hk3
  by_cases hk4 : b < 53993600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28194 b hb (by omega) hk4
  by_cases hk5 : b < 53993620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28195 b hb (by omega) hk5
  by_cases hk6 : b < 53993640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28196 b hb (by omega) hk6
  by_cases hk7 : b < 53993660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28197 b hb (by omega) hk7
  by_cases hk8 : b < 53993680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28198 b hb (by omega) hk8
  by_cases hk9 : b < 53993700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28199 b hb (by omega) hk9
  by_cases hk10 : b < 53993720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28200 b hb (by omega) hk10
  by_cases hk11 : b < 53993740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28201 b hb (by omega) hk11
  by_cases hk12 : b < 53993760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28202 b hb (by omega) hk12
  by_cases hk13 : b < 53993780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28203 b hb (by omega) hk13
  by_cases hk14 : b < 53993800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28204 b hb (by omega) hk14
  by_cases hk15 : b < 53993820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28205 b hb (by omega) hk15
  by_cases hk16 : b < 53993840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28206 b hb (by omega) hk16
  by_cases hk17 : b < 53993860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28207 b hb (by omega) hk17
  by_cases hk18 : b < 53993880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28208 b hb (by omega) hk18
  by_cases hk19 : b < 53993900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28209 b hb (by omega) hk19
  by_cases hk20 : b < 53993920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28210 b hb (by omega) hk20
  by_cases hk21 : b < 53993940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28211 b hb (by omega) hk21
  by_cases hk22 : b < 53993960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28212 b hb (by omega) hk22
  by_cases hk23 : b < 53993980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28213 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28214 b hb (by omega) (by omega)

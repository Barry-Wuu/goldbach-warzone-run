import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28240
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28241
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28242
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28243
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28244
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28245
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28246
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28247
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28248
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28249
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28250
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28251
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28252
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28253
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28254
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28255
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28256
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28257
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28258
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28259
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28260
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28261
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28262
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28263
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28264

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53994500 <= b) (hhi : b < 53995000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53994520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28240 b hb (by omega) hk0
  by_cases hk1 : b < 53994540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28241 b hb (by omega) hk1
  by_cases hk2 : b < 53994560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28242 b hb (by omega) hk2
  by_cases hk3 : b < 53994580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28243 b hb (by omega) hk3
  by_cases hk4 : b < 53994600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28244 b hb (by omega) hk4
  by_cases hk5 : b < 53994620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28245 b hb (by omega) hk5
  by_cases hk6 : b < 53994640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28246 b hb (by omega) hk6
  by_cases hk7 : b < 53994660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28247 b hb (by omega) hk7
  by_cases hk8 : b < 53994680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28248 b hb (by omega) hk8
  by_cases hk9 : b < 53994700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28249 b hb (by omega) hk9
  by_cases hk10 : b < 53994720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28250 b hb (by omega) hk10
  by_cases hk11 : b < 53994740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28251 b hb (by omega) hk11
  by_cases hk12 : b < 53994760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28252 b hb (by omega) hk12
  by_cases hk13 : b < 53994780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28253 b hb (by omega) hk13
  by_cases hk14 : b < 53994800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28254 b hb (by omega) hk14
  by_cases hk15 : b < 53994820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28255 b hb (by omega) hk15
  by_cases hk16 : b < 53994840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28256 b hb (by omega) hk16
  by_cases hk17 : b < 53994860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28257 b hb (by omega) hk17
  by_cases hk18 : b < 53994880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28258 b hb (by omega) hk18
  by_cases hk19 : b < 53994900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28259 b hb (by omega) hk19
  by_cases hk20 : b < 53994920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28260 b hb (by omega) hk20
  by_cases hk21 : b < 53994940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28261 b hb (by omega) hk21
  by_cases hk22 : b < 53994960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28262 b hb (by omega) hk22
  by_cases hk23 : b < 53994980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28263 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28264 b hb (by omega) (by omega)

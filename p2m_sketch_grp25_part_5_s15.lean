import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20350
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20351
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20352
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20353
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20354
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20355
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20356
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20357
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20358
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20359
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20360
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20361
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20362
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20363
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20364
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20365
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20366
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20367
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20368
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20369
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20370
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20371
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20372
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20373
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20374

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 54967000 <= b) (hhi : b < 54967500) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 54967020
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20350 b hb (by omega) hk0
  by_cases hk1 : b < 54967040
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20351 b hb (by omega) hk1
  by_cases hk2 : b < 54967060
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20352 b hb (by omega) hk2
  by_cases hk3 : b < 54967080
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20353 b hb (by omega) hk3
  by_cases hk4 : b < 54967100
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20354 b hb (by omega) hk4
  by_cases hk5 : b < 54967120
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20355 b hb (by omega) hk5
  by_cases hk6 : b < 54967140
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20356 b hb (by omega) hk6
  by_cases hk7 : b < 54967160
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20357 b hb (by omega) hk7
  by_cases hk8 : b < 54967180
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20358 b hb (by omega) hk8
  by_cases hk9 : b < 54967200
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20359 b hb (by omega) hk9
  by_cases hk10 : b < 54967220
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20360 b hb (by omega) hk10
  by_cases hk11 : b < 54967240
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20361 b hb (by omega) hk11
  by_cases hk12 : b < 54967260
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20362 b hb (by omega) hk12
  by_cases hk13 : b < 54967280
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20363 b hb (by omega) hk13
  by_cases hk14 : b < 54967300
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20364 b hb (by omega) hk14
  by_cases hk15 : b < 54967320
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20365 b hb (by omega) hk15
  by_cases hk16 : b < 54967340
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20366 b hb (by omega) hk16
  by_cases hk17 : b < 54967360
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20367 b hb (by omega) hk17
  by_cases hk18 : b < 54967380
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20368 b hb (by omega) hk18
  by_cases hk19 : b < 54967400
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20369 b hb (by omega) hk19
  by_cases hk20 : b < 54967420
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20370 b hb (by omega) hk20
  by_cases hk21 : b < 54967440
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20371 b hb (by omega) hk21
  by_cases hk22 : b < 54967460
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20372 b hb (by omega) hk22
  by_cases hk23 : b < 54967480
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20373 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20374 b hb (by omega) (by omega)

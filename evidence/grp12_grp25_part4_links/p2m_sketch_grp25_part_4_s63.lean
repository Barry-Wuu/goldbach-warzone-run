import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25496
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28065
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25497
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28066
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25498
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28067
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25499
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28068
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25500
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28069
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25501
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28070
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25502
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28071
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25503
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28072
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25504
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28073
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25505
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28074
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28075
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28076
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28077
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28078
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28079
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28080
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28081
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28082
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28083
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28084
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28085
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28086
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28087
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28088
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28089

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53991000 <= b) (hhi : b < 53991500) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53991020
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25496 b hb (by omega) hk0
  by_cases hk1 : b < 53991020
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28065 b hb (by omega) hk1
  by_cases hk2 : b < 53991040
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25497 b hb (by omega) hk2
  by_cases hk3 : b < 53991040
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28066 b hb (by omega) hk3
  by_cases hk4 : b < 53991060
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25498 b hb (by omega) hk4
  by_cases hk5 : b < 53991060
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28067 b hb (by omega) hk5
  by_cases hk6 : b < 53991080
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25499 b hb (by omega) hk6
  by_cases hk7 : b < 53991080
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28068 b hb (by omega) hk7
  by_cases hk8 : b < 53991100
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25500 b hb (by omega) hk8
  by_cases hk9 : b < 53991100
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28069 b hb (by omega) hk9
  by_cases hk10 : b < 53991120
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25501 b hb (by omega) hk10
  by_cases hk11 : b < 53991120
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28070 b hb (by omega) hk11
  by_cases hk12 : b < 53991140
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25502 b hb (by omega) hk12
  by_cases hk13 : b < 53991140
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28071 b hb (by omega) hk13
  by_cases hk14 : b < 53991160
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25503 b hb (by omega) hk14
  by_cases hk15 : b < 53991160
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28072 b hb (by omega) hk15
  by_cases hk16 : b < 53991180
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25504 b hb (by omega) hk16
  by_cases hk17 : b < 53991180
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28073 b hb (by omega) hk17
  by_cases hk18 : b < 53991200
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k25505 b hb (by omega) hk18
  by_cases hk19 : b < 53991200
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28074 b hb (by omega) hk19
  by_cases hk20 : b < 53991220
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28075 b hb (by omega) hk20
  by_cases hk21 : b < 53991240
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28076 b hb (by omega) hk21
  by_cases hk22 : b < 53991260
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28077 b hb (by omega) hk22
  by_cases hk23 : b < 53991280
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28078 b hb (by omega) hk23
  by_cases hk24 : b < 53991300
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28079 b hb (by omega) hk24
  by_cases hk25 : b < 53991320
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28080 b hb (by omega) hk25
  by_cases hk26 : b < 53991340
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28081 b hb (by omega) hk26
  by_cases hk27 : b < 53991360
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28082 b hb (by omega) hk27
  by_cases hk28 : b < 53991380
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28083 b hb (by omega) hk28
  by_cases hk29 : b < 53991400
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28084 b hb (by omega) hk29
  by_cases hk30 : b < 53991420
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28085 b hb (by omega) hk30
  by_cases hk31 : b < 53991440
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28086 b hb (by omega) hk31
  by_cases hk32 : b < 53991460
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28087 b hb (by omega) hk32
  by_cases hk33 : b < 53991480
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28088 b hb (by omega) hk33
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28089 b hb (by omega) (by omega)

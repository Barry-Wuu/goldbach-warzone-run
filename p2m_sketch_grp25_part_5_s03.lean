import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0051
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0052
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0053
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0054
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0055
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0056
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0057
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0058
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0059
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0060
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0061
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0062
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0063
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0064
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0065
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0066
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0067
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0068
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0069
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0070
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0071
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0072
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0073
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0074
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0075

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 54961000 <= b) (hhi : b < 54961500) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 54961020
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0051 b hb (by omega) hk0
  by_cases hk1 : b < 54961040
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0052 b hb (by omega) hk1
  by_cases hk2 : b < 54961060
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0053 b hb (by omega) hk2
  by_cases hk3 : b < 54961080
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0054 b hb (by omega) hk3
  by_cases hk4 : b < 54961100
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0055 b hb (by omega) hk4
  by_cases hk5 : b < 54961120
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0056 b hb (by omega) hk5
  by_cases hk6 : b < 54961140
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0057 b hb (by omega) hk6
  by_cases hk7 : b < 54961160
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0058 b hb (by omega) hk7
  by_cases hk8 : b < 54961180
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0059 b hb (by omega) hk8
  by_cases hk9 : b < 54961200
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0060 b hb (by omega) hk9
  by_cases hk10 : b < 54961220
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0061 b hb (by omega) hk10
  by_cases hk11 : b < 54961240
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0062 b hb (by omega) hk11
  by_cases hk12 : b < 54961260
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0063 b hb (by omega) hk12
  by_cases hk13 : b < 54961280
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0064 b hb (by omega) hk13
  by_cases hk14 : b < 54961300
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0065 b hb (by omega) hk14
  by_cases hk15 : b < 54961320
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0066 b hb (by omega) hk15
  by_cases hk16 : b < 54961340
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0067 b hb (by omega) hk16
  by_cases hk17 : b < 54961360
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0068 b hb (by omega) hk17
  by_cases hk18 : b < 54961380
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0069 b hb (by omega) hk18
  by_cases hk19 : b < 54961400
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0070 b hb (by omega) hk19
  by_cases hk20 : b < 54961420
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0071 b hb (by omega) hk20
  by_cases hk21 : b < 54961440
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0072 b hb (by omega) hk21
  by_cases hk22 : b < 54961460
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0073 b hb (by omega) hk22
  by_cases hk23 : b < 54961480
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0074 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0075 b hb (by omega) (by omega)

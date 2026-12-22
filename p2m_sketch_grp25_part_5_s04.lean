import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0076
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0077
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0078
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0079
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0080
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0081
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0082
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0083
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0084
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0085
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0086
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0087
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0088
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0089
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0090
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0091
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0092
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0093
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0094
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0095
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0096
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0097
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0098
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0099
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0100

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 54961500 <= b) (hhi : b < 54962000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 54961520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0076 b hb (by omega) hk0
  by_cases hk1 : b < 54961540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0077 b hb (by omega) hk1
  by_cases hk2 : b < 54961560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0078 b hb (by omega) hk2
  by_cases hk3 : b < 54961580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0079 b hb (by omega) hk3
  by_cases hk4 : b < 54961600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0080 b hb (by omega) hk4
  by_cases hk5 : b < 54961620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0081 b hb (by omega) hk5
  by_cases hk6 : b < 54961640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0082 b hb (by omega) hk6
  by_cases hk7 : b < 54961660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0083 b hb (by omega) hk7
  by_cases hk8 : b < 54961680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0084 b hb (by omega) hk8
  by_cases hk9 : b < 54961700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0085 b hb (by omega) hk9
  by_cases hk10 : b < 54961720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0086 b hb (by omega) hk10
  by_cases hk11 : b < 54961740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0087 b hb (by omega) hk11
  by_cases hk12 : b < 54961760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0088 b hb (by omega) hk12
  by_cases hk13 : b < 54961780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0089 b hb (by omega) hk13
  by_cases hk14 : b < 54961800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0090 b hb (by omega) hk14
  by_cases hk15 : b < 54961820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0091 b hb (by omega) hk15
  by_cases hk16 : b < 54961840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0092 b hb (by omega) hk16
  by_cases hk17 : b < 54961860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0093 b hb (by omega) hk17
  by_cases hk18 : b < 54961880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0094 b hb (by omega) hk18
  by_cases hk19 : b < 54961900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0095 b hb (by omega) hk19
  by_cases hk20 : b < 54961920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0096 b hb (by omega) hk20
  by_cases hk21 : b < 54961940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0097 b hb (by omega) hk21
  by_cases hk22 : b < 54961960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0098 b hb (by omega) hk22
  by_cases hk23 : b < 54961980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0099 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0100 b hb (by omega) (by omega)

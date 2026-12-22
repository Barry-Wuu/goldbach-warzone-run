import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25951
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25952
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25953
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25954
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25955
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25956
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25957
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25958
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25959
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25960
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25961
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25962
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25963
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25964
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25965
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25966
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25967
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25968
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25969
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25970
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25971
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25972
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25973
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25974
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25975

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53479000 <= b) (hhi : b < 53479500) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53479020
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25951 b hb (by omega) hk0
  by_cases hk1 : b < 53479040
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25952 b hb (by omega) hk1
  by_cases hk2 : b < 53479060
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25953 b hb (by omega) hk2
  by_cases hk3 : b < 53479080
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25954 b hb (by omega) hk3
  by_cases hk4 : b < 53479100
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25955 b hb (by omega) hk4
  by_cases hk5 : b < 53479120
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25956 b hb (by omega) hk5
  by_cases hk6 : b < 53479140
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25957 b hb (by omega) hk6
  by_cases hk7 : b < 53479160
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25958 b hb (by omega) hk7
  by_cases hk8 : b < 53479180
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25959 b hb (by omega) hk8
  by_cases hk9 : b < 53479200
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25960 b hb (by omega) hk9
  by_cases hk10 : b < 53479220
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25961 b hb (by omega) hk10
  by_cases hk11 : b < 53479240
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25962 b hb (by omega) hk11
  by_cases hk12 : b < 53479260
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25963 b hb (by omega) hk12
  by_cases hk13 : b < 53479280
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25964 b hb (by omega) hk13
  by_cases hk14 : b < 53479300
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25965 b hb (by omega) hk14
  by_cases hk15 : b < 53479320
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25966 b hb (by omega) hk15
  by_cases hk16 : b < 53479340
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25967 b hb (by omega) hk16
  by_cases hk17 : b < 53479360
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25968 b hb (by omega) hk17
  by_cases hk18 : b < 53479380
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25969 b hb (by omega) hk18
  by_cases hk19 : b < 53479400
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25970 b hb (by omega) hk19
  by_cases hk20 : b < 53479420
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25971 b hb (by omega) hk20
  by_cases hk21 : b < 53479440
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25972 b hb (by omega) hk21
  by_cases hk22 : b < 53479460
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25973 b hb (by omega) hk22
  by_cases hk23 : b < 53479480
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25974 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25975 b hb (by omega) (by omega)

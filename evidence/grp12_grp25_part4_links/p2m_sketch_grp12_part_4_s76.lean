import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25876
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25877
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25878
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25879
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25880
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25881
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25882
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25883
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25884
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25885
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25886
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25887
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25888
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25889
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25890
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25891
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25892
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25893
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25894
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25895
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25896
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25897
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25898
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25899
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25900

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53477500 <= b) (hhi : b < 53478000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53477520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25876 b hb (by omega) hk0
  by_cases hk1 : b < 53477540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25877 b hb (by omega) hk1
  by_cases hk2 : b < 53477560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25878 b hb (by omega) hk2
  by_cases hk3 : b < 53477580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25879 b hb (by omega) hk3
  by_cases hk4 : b < 53477600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25880 b hb (by omega) hk4
  by_cases hk5 : b < 53477620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25881 b hb (by omega) hk5
  by_cases hk6 : b < 53477640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25882 b hb (by omega) hk6
  by_cases hk7 : b < 53477660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25883 b hb (by omega) hk7
  by_cases hk8 : b < 53477680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25884 b hb (by omega) hk8
  by_cases hk9 : b < 53477700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25885 b hb (by omega) hk9
  by_cases hk10 : b < 53477720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25886 b hb (by omega) hk10
  by_cases hk11 : b < 53477740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25887 b hb (by omega) hk11
  by_cases hk12 : b < 53477760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25888 b hb (by omega) hk12
  by_cases hk13 : b < 53477780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25889 b hb (by omega) hk13
  by_cases hk14 : b < 53477800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25890 b hb (by omega) hk14
  by_cases hk15 : b < 53477820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25891 b hb (by omega) hk15
  by_cases hk16 : b < 53477840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25892 b hb (by omega) hk16
  by_cases hk17 : b < 53477860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25893 b hb (by omega) hk17
  by_cases hk18 : b < 53477880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25894 b hb (by omega) hk18
  by_cases hk19 : b < 53477900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25895 b hb (by omega) hk19
  by_cases hk20 : b < 53477920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25896 b hb (by omega) hk20
  by_cases hk21 : b < 53477940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25897 b hb (by omega) hk21
  by_cases hk22 : b < 53477960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25898 b hb (by omega) hk22
  by_cases hk23 : b < 53477980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25899 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25900 b hb (by omega) (by omega)

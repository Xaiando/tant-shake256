import Init

/- A model of the interface. A message selects an abstract stream, and a
   request reads a finite prefix. No properties of Keccak are assumed here.
   The statements hold for any element type, including bytes. -/
namespace TantSHAKE
variable {B : Type}

def readFrom (stream : Nat → B) (first : Nat) : Nat → List B
  | 0 => []
  | n + 1 => stream first :: readFrom stream (first + 1) n

def absorb (acc : List B) : List (List B) → List B
  | [] => acc
  | part :: rest => absorb (acc ++ part) rest

def record (xof : List B → Nat → B) (input : List B) :=
  readFrom (xof input) 0 64

def chunks (xof : List B → Nat → B) (parts : List (List B)) :=
  record xof (absorb [] parts)

theorem readLength (stream : Nat → B) (i n : Nat) :
    (readFrom stream i n).length = n := by
  induction n generalizing i with
  | zero => rfl
  | succ n ih =>
    rw [readFrom, List.length_cons, ih]

theorem recordLength (xof : List B → Nat → B) (input : List B) :
    (record xof input).length = 64 :=
  readLength _ _ _

-- Local structural proofs keep the transitive axiom set empty.
private theorem endNil (xs : List B) : xs ++ [] = xs := by
  induction xs with
  | nil => rfl
  | cons h _ ih => exact congrArg (List.cons h) ih

private theorem joinAssoc (xs ys zs : List B) :
    (xs ++ ys) ++ zs = xs ++ (ys ++ zs) := by
  induction xs with
  | nil => rfl
  | cons h _ ih => exact congrArg (List.cons h) ih

theorem absorbEq (acc : List B) (parts : List (List B)) :
    absorb acc parts = acc ++ parts.flatten := by
  induction parts generalizing acc with
  | nil => exact (endNil acc).symm
  | cons part rest ih =>
    rw [absorb, ih, joinAssoc]
    rfl

theorem chunkedEq (xof : List B → Nat → B) (parts : List (List B)) :
    chunks xof parts = record xof parts.flatten := by
  unfold chunks
  rw [absorbEq]
  rfl

theorem takeRead (stream : Nat → B) (i k n : Nat) (ok : k ≤ n) :
    (readFrom stream i n).take k = readFrom stream i k := by
  induction k generalizing i n with
  | zero => rfl
  | succ k ih =>
    cases n with
    | zero => exact False.elim (Nat.not_succ_le_zero k ok)
    | succ n =>
      change stream i :: (readFrom stream (i+1) n).take k =
        stream i :: readFrom stream (i+1) k
      exact congrArg (List.cons _) (ih _ _ (Nat.le_of_succ_le_succ ok))

-- A reference of length n checks exactly min 64 n bytes of the wrapper.
theorem commonPrefix (xof : List B → Nat → B) (input : List B) (n : Nat) :
    (record xof input).take (min 64 n) =
      (readFrom (xof input) 0 n).take (min 64 n) :=
  by
    have bounds : min 64 n ≤ 64 ∧ min 64 n ≤ n := by
      rw [Nat.min_def]
      split
      · exact ⟨Nat.le_refl _, by assumption⟩
      · exact ⟨Nat.le_of_lt (Nat.lt_of_not_ge (by assumption)), Nat.le_refl _⟩
    exact (takeRead _ _ _ _ bounds.1).trans (takeRead _ _ _ _ bounds.2).symm

#print axioms TantSHAKE.readLength
#print axioms TantSHAKE.recordLength
#print axioms TantSHAKE.absorbEq
#print axioms TantSHAKE.chunkedEq
#print axioms TantSHAKE.takeRead
#print axioms TantSHAKE.commonPrefix
end TantSHAKE

# Contribution: Hilal İbrahimoglu

- **GitHub:** [@hilalibrahimoglu34](https://github.com/hilalibrahimoglu34)
- **Student ID:** 229920269
- **Task:** Manual review of the eight examples in Section 4, “Examples”, of `results/error_analysis.md`.

## Review method

For each example, I compared:
1. **English original** with **Pivot, step 1** to check whether the Kurmanji → English pivot preserves the meaning.
2. **Pivot, step 1** with **Pivot, step 2** to check whether the English → Turkish step preserves the pivot meaning.
3. The explanatory comment above the example with the sentence pairs, to check whether the comment accurately describes the observed errors.

## Example-by-example findings

| Example | Error stage | Finding | Comment assessment |
|---|---|---|---|
| ntrex-0453 | No error | Step 1 preserves the original meaning; step 2 conveys the same meaning in Turkish. | Accurate: the direct output repeats a name, while the pivot output is a complete sentence. |
| ntrex-0825 | Step 1 | “Altering” in the English original becomes “alerted” in step 1, changing the meaning. Step 2 carries that wording into Turkish. | Not fully accurate: the comment says the pivot gets both points right, but the altering/alerted distinction is not preserved. |
| ntrex-0308 | No error | Step 1 retains that Rangers host Rapid Vienna on Thursday; step 2 conveys the same fixture and day. | Accurate: the direct route's “fifth day” error is described correctly. |
| ntrex-1855 | Step 1 | “Bridges” becomes “pigs” and “grieving” becomes “blue” in step 1. Step 2 largely carries these errors forward. | Accurate: the comment identifies the bridge/pig and mourn/blue errors. |
| ntrex-0205 | Step 2 | Step 1 retains 10 inches, but step 2 changes the measurement to 10 centimetres. | Accurate. |
| ntrex-1842 | Step 2 | The Kurmanji singular “te” is not represented by English “you”; step 2 chooses the plural/polite Turkish “yanınızda” rather than singular “seninle”. | Accurate: the comment explains the lost singular distinction. |
| ntrex-1584 | Step 1 | Friday becomes Monday and the earthquake/tsunami information is omitted in step 1. Step 2 largely preserves that incorrect/incomplete pivot. | Accurate: the comment identifies the wrong day and omitted event details. |
| ntrex-1248 | Step 1 | “Habitat” becomes “mining sites” in step 1; step 2 carries this mistaken meaning into Turkish as “madencilik alanları”. | Accurate. |

## Summary

- **No error:** 2 examples (ntrex-0453, ntrex-0308)
- **Step 1:** 4 examples (ntrex-0825, ntrex-1855, ntrex-1584, ntrex-1248)
- **Step 2:** 2 examples (ntrex-0205, ntrex-1842)

The review is based on the English original and the two pivot outputs shown in Section 4. The source file itself notes that the examples and comments have not been checked by a Kurmanji reader; this review does not claim independent Kurmanji-language verification.

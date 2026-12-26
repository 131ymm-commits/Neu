# How to judge a pair of functions

Each entry shows two Rust functions, A and B. Their own names are hidden (`f_A`, `f_B`). They come from different programs, so types and helper names differ.

The job of a function is what its caller gets: the result or the effect, said in one short sentence.

Answer with one of three codes:

- `same` - the same job done the same way. One shared function, with the data types and a few settings passed in, could serve both callers, and the two bodies follow the same steps.
- `other_way` - the same job done in a different way. One shared function could still serve both callers, but the bodies use a different algorithm, a different structure or different building blocks.
- `different` - different jobs. One function could not serve both callers. Being about the same topic (both draw a panel, both parse a file) is not enough.

For every entry first write in your notes the job of A and the job of B in up to 12 words each, then the code. Judge by the bodies. Do not guess from the hidden names, and do not search for the programs.

Save a JSON file {"1": {"a": "job of A", "b": "job of B", "code": "same"}, "2": ...} with every entry number.

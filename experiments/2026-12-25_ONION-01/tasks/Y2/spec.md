# yaml-pick — cut a small config out of a big YAML document

    yaml-pick FORMAT KEY... < DOCUMENT

Prints only the chosen parts of DOCUMENT as TOML, JSON or YAML. Every part stays at its own place in the nesting. Example: take the few settings one container needs out of a large common file.

## Input

DOCUMENT comes on standard input. It is one YAML document, read as `shyaml` reads it: merge keys are expanded, scalars have YAML 1.1 types (`yes` is a boolean, `012` is 10, `1e3` is a string). An empty DOCUMENT is null. Custom tags such as `!secret` stand only on scalars. FORMAT is `toml`, `json` or `yaml`. There is at least one KEY.

## Choosing

A KEY is a `shyaml` key, followed from the root as `shyaml get-value KEY` does it: `\.` and `\\` are escapes; in a mapping a part matches only the entry whose key is that string (the entry `80: x` has the number 80 as its key, so no part `80` matches it); in a sequence a part is an index, negative ones count from the end.

One addition: a part that is exactly `*` matches every entry of a mapping, whatever the type of its key, and every item of a sequence.

1. A KEY chooses all places that its parts lead to. A branch where some part does not match (`shyaml` would report an error there) is left out silently.
2. But a KEY that chooses no place at all is an error.
3. A chosen place is taken whole, even if another KEY goes deeper into it.

## Result

The result holds the chosen places and the mappings and sequences on the way to them, with nothing else in those.

4. Entries and items keep the order in which `shyaml` reads them from DOCUMENT; the order of the KEYs does not matter.
5. Skipped items of a sequence leave no gap: the chosen ones move together.
6. Every scalar and every key keeps the type `shyaml` gave it (a date is a date). A scalar with a custom tag is a tagged string, `!env 80` too.

The result is printed exactly as `remarshal -k --yaml-tags --yaml-expand-aliases -t FORMAT` prints this data. So `!secret x` stays a tag in YAML and becomes a mapping with the key `!secret` in JSON and TOML.

Example: `yaml-pick json 'jobs.*.name' on.push jobs.-1.os` for

    on: {push: 1}
    "on": {push: [main], pull_request: []}
    jobs:
      - {name: lint, os: linux}
      - {steps: []}
      - {os: macos, name: test}

prints (the first `on` is the boolean true, so `on.push` does not match it)

    {"on":{"push":["main"]},"jobs":[{"name":"lint"},{"os":"macos","name":"test"}]}

## Exit code

0, or 1 if `shyaml` cannot read DOCUMENT, a KEY chooses no place, or `remarshal` cannot write the result as FORMAT (for example, the top of a TOML file must be a mapping). With 1 standard output is empty. Standard error is not checked.

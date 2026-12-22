# FLAC Tag Alias Check

Read the raw Vorbis-comment fields in a native FLAC file. See which name a tag reader may prefer and whether alternate names disagree after an edit.

```sh
python flac_tag_alias_check.py song.flac
python -B -m unittest -v
```

- Checks TRACKTOTAL / TOTALTRACKS, DISCTOTAL / TOTALDISCS, and the year portion of DATE / YEAR. Matching dates with different precision are not treated as contradictory. Case-insensitive duplicate tags are preserved for inspection.
- Exit 0: no conflict or unrecognized value. Exit 1: a contradiction. Exit 2: malformed metadata, unsupported input, or a watched tag this narrow check cannot interpret as a positive integer or ISO-style year/date.
- Read-only, standard library, native FLAC only. Does not decode audio, parse Ogg, or rewrite tags.

The stale `TRACKTOTAL=15` / `TOTALTRACKS=12` case in [MediaTags #8342](https://github.com/meziantou/Meziantou.Framework/issues/8342) is covered by a fixture. Block layout follows [FLAC RFC 9639 §8.6](https://www.rfc-editor.org/rfc/rfc9639.html#section-8.6). This checks the artifact, not the library's read or write behavior.

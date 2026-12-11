# Approved river-village concept — UE checkpoint, 2026-12-11

State: technical geometry PASS; art CONDITIONAL. Native sibling `/Game/RiverConcept/L_RiverVillage_Concept` in RiverArt, no web release. Open it via the UE content browser. Original levels and browser games unchanged. Reference SHA256 `BEAC7D28F1F5DF7146519EED3BD16A91390CBB18D8F0991D846A2B8ED737DD75`; image remained local and is not used on a card or in the sky.

## Implementation

One isolated level writer; separate foliage and wall producers. Seven passes: licensed 4K sky, rutted sediment and flowing water, 647 graded gravel pieces, two cutbank meshes with 51 root strands, 10 local boulder wakes, six interlocking dry-stone display shells, and layered forest. The two early forest studies respectively looked too bare and too much like folded sheets. Final study uses solid asymmetric crowns and an independently shaded ridge. Layout and existing hidden collision remain separate from these display meshes.

Sky source: Poly Haven, **Kloofendal 48d Partly Cloudy (Pure Sky)**, CC0, 4K HDR SHA256 `3061C00A16ECAE748E84FD6C44C04804F539C118BB66325DB858BAD87B11BF88`. Published project packages contain the imported Unreal texture.

## Validation

`docs/qa/river-concept-native-20261211/`: unretouched 1536 × 1024 elevated, eye, and bank render targets from the **freshly reopened, disk-saved** level; separate authoring and cold geometry records; sanitized Gateway receipts. The 18 delivered packages matched the isolated rendered copies by SHA256. The 215 baseline content files were unchanged. Protected layout digest `6b0b1e0ae23ac9ac8cd9f9df8f07ac1727edc687417aaf61bc3784bd25b6ee21`, 615 objects. 12/12 wall and 14/14 ford traces. `offscreen-cinematic-v1` provenance, representative static images only. No network, pawn playthrough, device, movie or performance sign-off.

**Remaining gap:** crowns appear sculpted at the horizon, masonry joints read too regular, shallows lack the key art's broken reflections, and buildings need more convincing local decay. Next sample: scanned broadleaf tree clusters and stone bearing/contact against damp soil, judged at the same two distances. Do not label this 100% or final art.

## Reproduce

Use a real copy of the source project's `Content`, `Config`, and `.uproject` under `.local/concept-1211-isolated`. For fresh authoring omit its `RiverConcept` output; set `CONCEPT_HDR` to the specified licensed HDRI. Run `ue/Render-NeonOffscreen.ps1 -View RiverConcept -Frames 1 -OutputDirectory <fresh-directory>` and place `go.flag` in the output directory after launch. Set `CONCEPT_VERIFY=1` instead to cold-read an already authored sibling. The wrapper refuses duplicate scratch/unknown UE sessions. Do not modify the artist's primary editor session.

Gateway model and cost are provider-reported, not independently verified upstream. Unrelated private cinematic vault contained pending edits and was not overwritten or republished.

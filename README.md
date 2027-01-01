# Seven Colours — animation
A 24-second cinematic explanation of the seven-colour hexagonal tiling for the Hadwiger–Nelson problem, followed by a speculative seven-level structure and cosmic expansion. The latter is a visual metaphor, not proof of simulation. The planar tiling demonstrates that seven colours suffice; it is not a claim about whether the exact lower bound has been settled independently.

Created using GPT-6.3 Astra persistent reasoning, Blender, an original native Sound score, and Tiny Clips Studio 3. See the original [Tiny Clips](https://tinyclips.app/) project.

## Watch
- [Approved cinematic MP4](Hexagon-Universe-Cinematic-Scored.mp4), 1280×720, 24 fps, 24 s.
- [Actual Tiny Clips Studio export](Seven-Colours-TinyClips-Export.mp4), same duration and resolution.

## Edit / rebuild
- [Blender master](Hexagon-Universe-Corrected.blend): 1920×1080 canvas, 24 fps, frames 1–576. Verified opening in Blender 5.3.1; originally created in Blender 4.3.2; no external image or linked library dependencies.
- [Original procedural Python source](hexagon-corrected.py): build with Blender, e.g. `blender -b -P hexagon-corrected.py -- --output ./render --blend ./render/hexagon.blend`. Add `--final --render` to render all frames. The delivered preview is 720p.
- [Tiny Clips project](tinyclips/Seven%20Colours%20-%20Cinematic%20Score.tinyclips): download/clone the entire repository, keep the MP4/WAVs together in the `tinyclips/` folder, then open the manifest with Tiny Clips Studio 3.0.0.0 or import through its project workflow. All seven audio clips are separately editable. The original full timed WAV is also included. These are chronological cuts of one stereo score, not separate instrument stems.

## Audio-lane reproduction
Tracked in [Tiny Clips issue #915](https://github.com/jamesmontemagno/tiny-clips/issues/915). The sixth clip (Cosmic reveal) appears on an unnecessary second lane although the audio is sample-contiguous. The project intentionally preserves this display behavior; the rendered video has no actual audio gap.

![Actual Studio screenshot showing expected and unexpected placement](docs/audio-lane-reproduction.jpg)

Clip 05 ends at computed 17.333333333333336 s; clip 06 begins at 17.333333333333332 s. Both represent frame 416, and the source WAVs concatenate exactly. A strict double comparison misclassifies them as overlapping.

## Verification
- Studio opened the manifest and reported seven clips, one video, 24 s.
- Seven WAV cuts reconstructed all 1,152,000 stereo sample frames of the approved 48 kHz source exactly.
- Native Tiny Clips export decoded 576 H.264 frames, 1280×720, 24 fps and 24 s of 48 kHz stereo AAC. Decoded audio correlation with original score: 0.99986865; RMS at all six joins closely matched. No audio gap at the visual lane boundary.
- Original Blender master opened successfully; external dependencies: none.
- Source-only/API credentials, logs, private paths and unrelated project material are not included. The original score is a stereo mix (no separate instrumental stems were generated).

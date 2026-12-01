# Coffee in Motion

A scroll-driven pour-over study built with Blender, TypeScript, and Vite. Follow the same dose of coffee through **Beans**, **Grind**, **Prepare**, **Drip**, and **Sip**. Scroll backward to reverse the grinder, separate the filter assembly, or rewind the pour.

Native scroll position selects one of 1,033 original Blender poses. The grinder makes one full turn over 1,920 CSS pixels of travel. Every eight pixels advance the walnut handle by 1.5°. The body stays planted, and reversing to the same scroll position selects the same image. [Watch the real-time grinder scrub](studio/Grinder%20scrub.mp4).

The original 120-frame sequence sampled 12 handle positions in the first revolution and seven in the second. Its largest jump was 51.8°. [Original walkthrough](studio/Coffee%20in%20Motion%20preview.mp4).

## Run locally

Use Node.js 22.12 or later. From this directory:

```sh
npm ci
npm run dev
```

For the production site:

```sh
npm run build
npm run preview
```

Open the address Vite prints. The build checks the pose timeline and every image atlas before producing `dist/`. Serve that directory from the root of a static host.

## Using the experience

Scroll, tap a chapter along the bottom, or open **Chapter index**. The button beside the brewing cue advances one chapter. **Brew again** returns to the first bean. Chapter links accept keyboard focus. The bottom rail also supports Left, Right, Home, and End.

With reduced motion enabled in the operating system, the experience becomes five illustrated chapters. The site selects its portrait composition on portrait screens up to 760 CSS pixels wide.

## Editing the sequence

Open the [editable scene](studio/Coffee%20in%20Motion.blend) in Blender. Frames 0, 22, 44, 68, and 101 mark the chapter boundaries. The scene contains separate desktop and portrait cameras, a sculpted coffee bean, articulated equipment, and animated liquid levels.

The source scripts beside the scene rebuild the geometry, materials and timeline. To re-render edits made directly to the saved Blender file, run the following from the project directory with Blender on your path:

```sh
poses=$(mktemp -d)
blender --background 'studio/Coffee in Motion.blend' --python-exit-code 1 \
  --python tools/render_poses.py -- "$poses"
python3 tools/pack_motion.py "$poses"
npm run build
```

The packing script uses Python with Pillow. Start a new temporary directory after changing the scene. Reusing a directory resumes an interrupted render. To regenerate the editable scene from its Python sources, first run `blender --background --python studio/sequence.py -- --build`.

The crank runs at constant angular speed from Blender time 22 to 42, sampled twelve times per scene frame. The other actions use eight genuine subframes per scene frame. Each group of four poses shares a cropped WebP atlas. The browser applies the desktop or portrait crop at draw time and retains nearby atlases for scrubbing in both directions.

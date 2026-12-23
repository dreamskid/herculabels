---
title: HercuLabels viewer
emoji: 📜
colorFrom: gray
colorTo: yellow
sdk: static
pinned: false
license: cc-by-nc-4.0
hf_oauth: true
hf_oauth_scopes:
  - write-discussions
---

One page per annotated canvas of [HercuLabels](https://huggingface.co/datasets/Dreamskid/herculabels): the CT under each
annotated zone at seven depths, the ink and blank layers with sliders, an ink map, a cut in the scan through the
thickest stroke, and the measured depth of the ink. Also: the Greek letters read on the canvases, each scroll in 3D with
its segments, and how to load the data.

Signed in with a Hugging Face account, a reader marks a canvas or a letter as looking right or wrong and leaves a dated
note. The reviews are public, kept as discussions of
[Dreamskid/herculabels-reviews](https://huggingface.co/datasets/Dreamskid/herculabels-reviews) under the reader's
account name. The sign-in asks for the reader's account name and one permission, writing discussions; the page keeps
the session in the browser tab and sends it to Hugging Face only.

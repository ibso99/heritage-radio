# Failures and fixes

## The score was hard to hear in the radio cut

**What happened.** Friends who listened to the first radio cut liked the Afaan Oromo narration but could not hear the background music clearly.

**What changed.** I replaced the quiet pulse with an original instrumental track and mixed it so the music drops while the narrator speaks and comes forward in the pauses. The rerun reused all six cached narration takes, so I could revise the mix without generating the speech again.

## The first keyframe run stopped before reaching Cloudflare

**What happened.** The first run could not find the basket photo at `references/taee.jpg`. Once the photo was in place, the next run stopped because the Cloudflare token variable in the local environment had a different name from the one the script reads.

**What changed.** I put the photo at the expected path, corrected the variable name, and retried just S01. The run produced `outputs/keyframes/s01.png`, which I reviewed before generating the other stills.

## The basket reference overwhelmed the scene prompts

**What happened.** Reusing the opening basket image across unlike shots produced several versions of the same close-up. In the first cut, the viewer could hear about a walk and a coffee farm without seeing either clearly. A later continuity test matched the people and path in S02 and S04, but made the basket large enough to hide two walkers.

**What changed.** I removed the basket reference from the walking and landscape shots. I held the walking group and path consistent with a reference from S04 and revised S02 so the ta'ee hangs below the waist and all three people stay visible. I gave the harvest three distinct images: arriving at the coffee farm, picking a cherry from the branch, and seeing the cherries collected in the ta'ee. I checked the revised vertical cut to make sure the people and basket stayed visible.

## The Wan motion test could not run on Colab

**What happened.** I prepared a Wan 2.2 image-to-video test for S06, the coffee-picking close-up. It used `outputs/keyframes/s06.png` and the S06 `motion_prompt` from `storyboard.json`. I could not connect to a GPU runtime in Colab. Wan never generated a clip, and the assembler correctly reported that it could not find an MP4 to insert.

**Fallback.** I kept the approved still and used FFmpeg's slow zoom. Both 75-second cuts retain the framing of the hand and cherry, and the transition to the basket still works. I kept the notebook and storyboard prompt so I can retry the test later.

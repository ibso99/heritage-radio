# Experiments

| Question | Change | Observed result |
|---|---|---|
| Can Afaan Oromo listeners follow the synthetic narration? | Generated the radio cut with the author’s own Afaan Oromo phrasing and shared it with friends. | They said the narration sounded good and the score was difficult to hear. |
| Can a more audible score leave room for speech? | Replaced the low pulse with an original instrumental and lowered it during narration. | The author approved the revised mix. All six narration takes were reused. |
| Can the ta’ee reference preserve the woven shape? | Conditioned S01 on the basket photo. | The author approved the opening image after checking it against the reference. |
| Can the opening reference guide every scene? | Reused the opening frame and basket photo for multiple shots. | The resulting cut repeated the basket close-up even in the walking and farm scenes. |
| Can the farm read clearly before the harvest? | Generated S05 from a centered coffee-farm landscape prompt without the basket reference. | The path and coffee shrubs were recognizable in both aspect ratios. |
| Can the ending visually return to the walk? | Replaced the last basket close-up with an empty winding path. | S08 now echoes the red path and hills from the walking scene. |
| Can three images make the harvest easier to follow? | Replaced S06 with a hand picking a cherry from a branch and used S07 to show the cherries in the ta’ee. | Picking and collecting read as separate actions in both cuts. |
| Can an image reference make the walkers consistent? | Conditioned S02 on S04 after a Slack viewer commented on the people and setting. | The first result had an oversized basket. The next prompt kept all three walkers visible and held the basket below the waist. |
| Would image-to-video make picking the cherry clearer? | Prepared an S06 test with Wan 2.2 and attempted to connect to a Colab GPU. | No GPU connection was available for the test, so the model produced no clip. The chosen cut retained FFmpeg motion. |
| Does a narration edit trigger just one new take? | Changed S05 in a temporary storyboard from the full harvesting line to “Buna funnaanne.” | The terminal recorded one new S05 take and five cache hits. The separate recorded walkthrough shows a cache miss and then all six takes reused on its next run. |

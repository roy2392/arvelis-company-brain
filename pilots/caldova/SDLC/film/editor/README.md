# Caldova · Can we ship Checkout?

The first film follows the refund incident from the release decision to the proposed skill changes. The shorter cut starts at the dreaming chapter. Read [the review notes](../Caldova-Review.md) for the evidence and limits.

## Editing

- Open [Caldova-Checkout.drawio](../Caldova-Checkout.drawio) to edit the single pilot page. The source diagram remains separate. The diagram and detail crops are in assets.
- Review narration.txt and cuts.json for the script and shot boundaries. The audio files contain the mixed-length stock English narration and licensed music as separate tracks.
- Change the composition in edit.py. Run `python3 edit.py` to rebuild index.html. To render both films, run `sh package.sh` in a fresh directory with Python 3, Node.js, npm, and FFmpeg available. Keep the generated files in the parent folder. Rendering may take several minutes.
- The English captions are separate SRT files and also selectable tracks in both MP4s. If timing changes, adjust the captions and chapter mapping in finish.py.

The footage comes from Caldova pilot sessions. Product shots are cropped and retimed. All examples use synthetic release records. Service names and icons identify the respective products. Keep the private review material within the authorized audience. See Music-credit.txt for soundtrack attribution and license.

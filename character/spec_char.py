"""Typed checklist for the character reference image, derived from the character description."""
TRAITS = {
    "hair": ("The woman has a short copper-red bob haircut with a straight fringe.", True),
    "beanie": ("She wears a mustard-yellow knitted beanie with a white pom-pom.", True),
    "jacket": ("She wears a dark green quilted puffer jacket.", True),
    "zipper": ("The jacket has a visible red zipper or red zipper pull.", True),
    "scarf": ("She wears a cream cable-knit scarf.", True),
    "boots": ("She wears brown lace-up winter boots.", True),
    "mug": ("She holds a red mug with two thin cream stripes.", True),
    "full_body": ("The whole body is visible from the top of the beanie to the boots.", True),
    "hands": ("The hands and fingers look anatomically wrong (extra, missing or fused fingers).", False),
    "face": ("The face looks distorted, asymmetric or uncanny.", False),
    "extra_people": ("There is more than one person in the image.", False),
    "text": ("The image contains text, letters, logos or a watermark.", False),
}

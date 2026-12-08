PERSON_PROMPT='''Analyze only the selected person's VISIBLE CLOTHING, not their body, face, identity, mood, age, gender, ethnicity, skin tone, or other sensitive traits.
Describe garment evidence conservatively. Classify:
- garment_fit: oversized, relaxed, regular, slim, fitted, tight, mixed, or unknown
- silhouette: structured, straight, tapered, flowing, layered, athletic, mixed, or unknown
- current_style: concise clothing style such as casual, smart-casual, business, formal, sporty, streetwear, classic, minimalist, bohemian, or unknown
- patterns and layering as visible garment details
If framing or occlusion is insufficient, use "unknown"; never infer fit from the person's body.
Return one JSON object only with:
{"upper_body":"...", "lower_body":"...", "outerwear":"...", "footwear":"...", "dominant_colors":[], "accessories":[], "patterns":[], "layers":[], "garment_fit":"...", "silhouette":"...", "current_style":"...", "style_confidence":0.0, "confidence":0.0}'''

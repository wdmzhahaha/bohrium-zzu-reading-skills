# Example edit transcript (illustrative only)

    python scripts/deck.py edit --spec examples/deck-spec.json \
        --set "slide:3.title=The coated electrode reaches 92% faradaic efficiency at -0.8 V" \
        --build --out /tmp/example --source examples/paper-excerpt.md

The rebuild keeps the theme, the type scale and the evidence line, and appends the change to
`change_log` in result.json. Nothing else on the slide moves.

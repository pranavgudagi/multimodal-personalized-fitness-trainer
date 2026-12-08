# AI Personal Fitness Tracker frontend design

Reference: https://monid.ai/. Firecrawl branding and page capture identified white surfaces, electric blue (#0016D7), Inter body type, monospace utilities, and a compact navigation bar above a large product headline. A full-page screenshot was returned as a remote URL; visual pixel inspection was unavailable. No reference assets are reused.

AI Personal Fitness Tracker uses its existing React, Tailwind, and Radix stack. The implemented tokens are centralized in src/index.css and exposed to Tailwind through semantic aliases. Light mode uses white and neutral gray, and dark mode uses charcoal with a lighter blue for legibility. Blue indicates active or successful states, with amber and red reserved for warnings and errors. Inter carries the interface, and IBM Plex Mono is reserved for commands and technical readouts.

The home page presents the full project name, a Start exercising action, and links to each training tool. Inner screens share the same theme and navigation.

# Shared schemas and page templates

One fixed format for data, one design for pages.

- `schemas/news_item.v1.json`: what Gemini returns for one local news item (given as `response_schema`). Field rules stop the errors seen in tests: `quote_kind` direct or reported, a separate `venue`, `stance` null for people only named in a demand, `urban_area` and `ward` place types, codes only from the district list.
- `schemas/news_item.v1.1.json` (current): adds people `kind` (political_leader, local_key_person, official, citizen), `profession` (doctor, hospital or school owner, contractor, trader and others) and `institutions` (hospitals, schools, firms, trusts, associations). Names are pulled from every item, not only political ones.
- `schemas/topic_list.v1.json`: fixed topic codes. New codes only in a new version.
- `schemas/page_data.v1.json`: the data file behind one page. Page types include `key_person` (uses the leader layout) and `institution`.
- `templates/`: `page.html.j2`, `style.css`, `app.js`. Every page uses these; a page never adds its own CSS. A new need becomes a new shared block type.
- `build_pages.py DATA.json OUT.html --scrub scrub.py`: checks the data file against the schema, allows only `<b> <i> <br>` and citation links in text, renders the page and runs it through the scrub step.

Page data files and built pages are kept in the project's shared files, not in this repo.

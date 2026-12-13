# Publication and reproduction

[Public source](https://github.com/pranav-pokkula/continuum) · [Guided Review](https://continuum-tau-ten.vercel.app/?view=guide) · [Codelab](https://continuum-tau-ten.vercel.app/docs/codelab/)

The public workstation is the recorded-only export. Its routes and JSON files are static. For local preview from the checkout root, build with Node.js 22 and Python 3.9+.

```sh
npm --prefix frontend ci
npm --prefix frontend run build
python3 scripts/export_explorer.py --out build/review-workstation
python3 -m http.server 8040 --bind 127.0.0.1 --directory build/review-workstation
```

Open http://127.0.0.1:8040/?view=guide and follow the codelab. The industrial schema and Git cases are in the Passport selector. The static export excludes local job endpoints, build tools, credentials and guest software.

Verify the release by running `sh scripts/check_recorded_release.sh`. Its negative exercises require an incompatible release to return 1, absent evidence to return 2 and a corrupted witness to return 3. The hosted workflow uses the same script. All QNX observations in this workflow come from reviewed recordings.

To deploy only the generated static output on Vercel, link a directory outside the source checkout to the project in the authorized Hobby scope. Copy the public export to `.vercel/output/static/` inside that directory. Write a version 3 Build Output API config in `.vercel/output/config.json` with filesystem routing, then run `vercel deploy --prebuilt --prod` from the linked directory. Check the public production alias in a fresh browser and record the verified URL. [Vercel CLI](https://vercel.com/docs/cli/deploy) · [Build Output API](https://vercel.com/docs/build-output-api/v3)

Review the source and evidence, QNX terms, ownership and AI assistance disclosure before submitting. Use the [official narrated demonstration](https://youtu.be/-sRhJjBfKG8) in the Devpost video field. The [caption-only edition](https://youtu.be/Lz0pHefKGjU) remains available to reviewers who received that link. The eight drafts are designed for link delivery with only the two-page brief as an optional attachment. Test the public entry links in a signed-out browser and complete submission through the owner’s account.

Internal target December 14, 2026 at 8 p.m. Eastern. Official deadline December 15, 2026 at 2 p.m. Eastern. [Contest rules](https://qnx.devpost.com/rules) · [Official dates](https://qnx.devpost.com/details/dates) · [AI assistance](../AI_ASSISTANCE.md)

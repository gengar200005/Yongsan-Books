# Public MARC edition verification

The Columbia University Libraries November 29, 2026 CLIO snapshot lists 111 MARCXML gzip partitions. Partitions 001–110 are approximately 58–59 MB each and partition 111 is approximately 28 MB. Columbia publishes the records under CC0 1.0 and requests attribution. Columbia's neighboring deletes list contains control numbers, with the bibliographic data in the XML partitions. Use partitions from a single dated snapshot.

- Terms and coverage [Columbia CLIO Open Data](https://library.columbia.edu/about/lib-ops/clio-data.html)
- Files [Columbia CLIO snapshot directory](https://lito.cul.columbia.edu/extracts/ColumbiaLibraryCatalog/full/)
- Retrospective option [Library of Congress MDSConnect Books All](https://www.loc.gov/cds/products/MDSConnect-books_all.html). Use the 2016 XML downloads. Coverage ends at the retrospective snapshot. The Library offers these datasets at no cost, chiefly for research and development.
- UK option [The Linked Open British National Bibliography](https://www.data.gov.uk/dataset/6fa6a421-e515-4ab7-bbd6-1e60c2b60706/the-linked-open-british-national-bibliography). The current CC0 service offers downloads per entity. The archived dumps use RDF and require a separate parser.
- Other U.S. source [Seattle Public Library inventory](https://catalog.data.gov/dataset/library-collection-inventory). It offers public CSV, XML, and JSON exports. Its schema and record-level language evidence need separate validation before its output can be used for edition verification.

## Download and resume

In a network-enabled PowerShell session, create the cache beneath the existing `staging/work-collections` directory. Open the official index and verify today's partition count and snapshot before substituting a later release. From the `yongsan` directory, the November snapshot commands are:

```powershell
$marcCache = Join-Path (Get-Location) 'staging/work-collections/marc-cache/columbia-2026-11-29'
New-Item -ItemType Directory -Path $marcCache -Force | Out-Null
foreach ($partition in 1..111) {
    $name = 'extract-{0:000}.xml.gz' -f $partition
    $file = Join-Path $marcCache $name
    if (Test-Path -LiteralPath $file -PathType Leaf) { continue }
    $url = "https://lito.cul.columbia.edu/extracts/ColumbiaLibraryCatalog/full/$name"
    curl.exe -fLSs --connect-timeout 20 --retry 2 --output "$file.partial" $url
    if ($LASTEXITCODE -ne 0) { throw "Download failed for $name" }
    Move-Item -LiteralPath "$file.partial" -Destination $file
}
$partitions = (Get-ChildItem -LiteralPath $marcCache -Filter '*.xml.gz' -File | Sort-Object Name).FullName
python staging/repo/updates/2026-12/marc/extract_marc.py --institution columbia --inventory staging/work-collections/2026-12-inventory.sqlite --books staging/baseline-fbe980b-books.json --output staging/work-collections/marc-results $partitions
```

The Library of Congress XML partitions are listed on its Books All page under 2016 → XML. Save them in a separate cache and pass `--institution loc`. Use `--candidates staging/edition-lookup-input.json` instead of `--inventory` and `--books` for the smaller web-lookup input.

The scanner writes an evidence CSV and a summary with partition hashes and record counts. Completed input partitions have individual JSON checkpoints keyed by contents, target list, and parser. Re-run with all acquired files to assemble the combined results. Process gzip files directly. Submit the evidence CSV to the holdings reconciler separately. Before using new evidence, inspect the CSV's `review` entries and the supplied publisher, title, author, and volume agreement, including conflicting qualifiers and records. An exact external record can confirm edition details. Its holdings describe the external institution.

## December 1 attempt

The public index and terms were accessible. The local environment failed to connect to Columbia, LC, and GitHub raw downloads. The web retrieval service rejected the Columbia gzip content type and did not expose the LC download. The Microsoft Edge browser authorization timed out. No bulk partition was obtained, so real bulk records and matches remain unmeasured. The file reader was exercised with a small temporary fixture covering gzip XML, checksum-based ISBN-10 normalization, 020z exclusion, electronic and non-English rejection, and checkpoint replay. The separately named public catalog supplement contains individual records consulted through publicly readable official catalog pages.

import os
import tempfile
from ppiris.training_and_inference.data_io import parse_fasta_ids
from Bio import SeqIO

FASTA = """>A first protein
MKWVTFISLLLLFSSAYSRGVFRRDAHKSEVAHRFKDLG
>B second one with spaces in header
GAVLILALLVLKKSNLLNAT
>A duplicate id to test behavior
MSSSSSSSSSSSSSSSSSSS
>casedID mixedCase
MKTIIALSYIFCLVFADYKDDDDK
"""

def test_parse_fasta_ids_order_and_tokenization():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "toy.fa")
        with open(path, "w") as f:
            f.write(FASTA)
        ids = parse_fasta_ids(path)
        # SeqIO uses .id which is tokenized up to first whitespace.
        assert ids == ["A", "B", "A", "casedID"]

def test_parse_fasta_ids_duplicates_preserved():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "toy.fa")
        with open(path, "w") as f:
            f.write(FASTA)
        ids = parse_fasta_ids(path)
        assert ids.count("A") == 2, "duplicate FASTA IDs should be preserved in order"

def test_fasta_roundtrip_seqio_id_tokenization():
    # Extra guard: write via SeqIO and read back
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord
    with tempfile.TemporaryDirectory() as tmp:
        recs = [
            SeqRecord(Seq("MKT"), id="X", description="X desc"),
            SeqRecord(Seq("AAA"), id="Y Z", description="with space"),  # id includes space → SeqIO will still store .id as 'Y Z', .name as 'Y'
        ]
        path = os.path.join(tmp, "toy2.fa")
        SeqIO.write(recs, path, "fasta")
        ids = parse_fasta_ids(path)
        # Biopython keeps the 'id' field exactly as given, so tokenization happens on parsing
        assert ids[0].startswith("X")
        assert ids[1].split()[0] in ("Y", "Y Z")  # allow either, depending on Biopython version

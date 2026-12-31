import pytest
from sqlalchemy import and_

from astrodb_utils import AstroDBError
from astrodb_utils.instruments import (
    get_db_instrument,
    ingest_instrument,
)


def test_ingest_instrument_metadata(db):
    keys = dict(telescope="MetadataScope", instrument="Camera", mode="imaging")
    ingest_instrument(
        db,
        **keys,
        description="Wide-field camera",
        reference="Refr20",
        telescope_description="Survey telescope",
        telescope_reference="Prob83",
    )
    # Re-ingesting an existing mode must not overwrite its metadata.
    ingest_instrument(db, **keys, description="Replacement", reference="Prob83")

    telescope = (
        db.query(db.Telescopes)
        .filter(db.Telescopes.c.telescope == keys["telescope"])
        .table()
    )
    assert len(telescope) == 1
    assert telescope["description"][0] == "Survey telescope"
    assert telescope["reference"][0] == "Prob83"

    instrument = (
        db.query(db.Instruments)
        .filter(db.Instruments.c.telescope == keys["telescope"])
        .table()
    )
    assert len(instrument) == 1
    assert instrument["description"][0] == "Wide-field camera"
    assert instrument["reference"][0] == "Refr20"


@pytest.mark.parametrize("field", ["reference", "telescope_reference"])
def test_missing_publication_leaves_no_partial_rows(db, field):
    telescope = "MissingRefScope"
    args = {"telescope": telescope, "instrument": "Camera", "mode": "imaging", field: "MissingRef"}

    with pytest.raises(AstroDBError) as error:
        ingest_instrument(db, **args)
    assert "MissingRef" in str(error.value)
    assert ingest_instrument(db, **args, raise_error=False) is None

    for table in (db.Telescopes, db.Instruments):
        assert len(db.query(table).filter(table.c.telescope == telescope).table()) == 0


def test_ingest_instrument(db):
    #  TESTS WHICH SHOULD WORK

    #  test adding just telescope
    ingest_instrument(db, telescope="test")
    telescope_db = (
        db.query(db.Telescopes).filter(db.Telescopes.c.telescope == "test").table()
    )
    assert len(telescope_db) == 1
    assert telescope_db["telescope"][0] == "test"

    #  test adding new telescope, instrument, and mode
    tel_test = "test4"
    inst_test = "test5"
    mode_test = "test6"
    ingest_instrument(db, telescope=tel_test, instrument=inst_test, mode=mode_test)
    telescope_db = (
        db.query(db.Telescopes).filter(db.Telescopes.c.telescope == tel_test).table()
    )
    instrument_db = (
        db.query(db.Instruments)
        .filter(
            and_(
                db.Instruments.c.mode == mode_test,
                db.Instruments.c.instrument == inst_test,
                db.Instruments.c.telescope == tel_test,
            )
        )
        .table()
    )
    assert len(telescope_db) == 1, "Missing telescope insert"
    assert telescope_db["telescope"][0] == tel_test
    assert len(instrument_db) == 1
    assert instrument_db["instrument"][0] == inst_test
    assert instrument_db["mode"][0] == mode_test

    #  test adding common mode name for new telescope, instrument
    tel_test = "test4"
    inst_test = "test5"
    mode_test = "Prism"
    print(db.query(db.Telescopes).table())
    print(db.query(db.Instruments).table())
    ingest_instrument(db, telescope=tel_test, instrument=inst_test, mode=mode_test)
    mode_db = (
        db.query(db.Instruments)
        .filter(
            and_(
                db.Instruments.c.mode == mode_test,
                db.Instruments.c.instrument == inst_test,
                db.Instruments.c.telescope == tel_test,
            )
        )
        .table()
    )
    assert len(mode_db) == 1
    assert mode_db["mode"][0] == mode_test

    #  TESTS WHICH SHOULD FAIL
    #  test with no variables provided
    with pytest.raises(AstroDBError) as error_message:
        ingest_instrument(db)
    assert "Telescope, Instrument, and Mode must be provided" in str(
        error_message.value
    )

    #  test with mode but no instrument or telescope
    with pytest.raises(AstroDBError) as error_message:
        ingest_instrument(db, mode="test")
    assert "Telescope, Instrument, and Mode must be provided" in str(
        error_message.value
    )


@pytest.mark.parametrize(
    "telescope, instrument, mode",
    [
        ("2MASS", "2MASS", "imaging"),
        ("WISE", "wise", "imaging"),
    ],
)
def test_get_db_instrument(db, telescope, mode, instrument):
    result = get_db_instrument(db, telescope=telescope, instrument=instrument, mode=mode)
    assert result is not None


def test_get_db_instrument_errors(db):
    #  TESTS WHICH SHOULD FAIL
    with pytest.raises(AstroDBError) as error_message:
        get_db_instrument(db, telescope="JWST", instrument="test", mode="test")
    assert "not found in database" in str(error_message.value)
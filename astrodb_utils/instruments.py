import logging

import sqlalchemy.exc
from sqlalchemy import and_

from astrodb_utils import exit_function

__all__ = [
    "ingest_instrument",
    "get_db_instrument"
]

logger = logging.getLogger(__name__)


def ingest_instrument(
    db,
    *,
    telescope=None,
    instrument=None,
    mode=None,
    description=None,
    reference=None,
    telescope_description=None,
    telescope_reference=None,
    raise_error=True,
):
    """
    Insert a telescope and, if supplied, an instrument and observing mode.

    Metadata is only added to new rows. Existing entries are not updated.

    Parameters
    ----------
    db: astrodbkit.astrodb.Database
        Database object created by astrodbkit
    telescope: str
    instrument: str
    mode: str
    description: str, optional
        Description of the instrument or observing mode.
    reference: str, optional
        Existing Publications reference for the instrument or observing mode.
    telescope_description: str, optional
        Description of the telescope.
    telescope_reference: str, optional
        Existing Publications reference for the telescope.
    raise_error: bool, optional
        Raise AstroDBError on failure (default) or log a warning and return.

    Returns
    -------

    None

    """

    # Make sure enough inputs are provided
    if telescope is None and (instrument is None or mode is None):
        msg = "Telescope, Instrument, and Mode must be provided"
        return exit_function(msg, raise_error)

    msg_search = f"Searching for {telescope}, {instrument}, {mode} in database"
    logger.debug(msg_search)

    # Search for the inputs in the database
    telescope_db = (
        db.query(db.Telescopes).filter(db.Telescopes.c.telescope == telescope).table()
    )
    mode_db = (
        db.query(db.Instruments)
        .filter(
            and_(
                db.Instruments.c.mode == mode,
                db.Instruments.c.instrument == instrument,
                db.Instruments.c.telescope == telescope,
            )
        )
        .table()
    )

    if len(telescope_db) == 1 and len(mode_db) == 1:
        msg_found = (
            f"{telescope}-{instrument}-{mode} is already in the database. Nothing added."
        )
        logger.info(msg_found)
        return

    rows = []
    if telescope is not None and len(telescope_db) == 0:
        telescope_add = {"telescope": telescope}
        if telescope_description is not None:
            telescope_add["description"] = telescope_description
        if telescope_reference is not None:
            telescope_add["reference"] = telescope_reference
        rows.append((db.Telescopes, telescope_add))

    if (
        telescope is not None
        and instrument is not None
        and mode is not None
        and len(mode_db) == 0
    ):
        instrument_add = {"instrument": instrument, "mode": mode, "telescope": telescope}
        if description is not None:
            instrument_add["description"] = description
        if reference is not None:
            instrument_add["reference"] = reference
        rows.append((db.Instruments, instrument_add))

    if not rows:
        return

    # Validate only references that will be inserted, even if SQLite foreign keys are off.
    for _, values in rows:
        ref = values.get("reference")
        if ref is not None:
            publication = (
                db.query(db.Publications)
                .filter(db.Publications.c.reference == ref)
                .table()
            )
            if len(publication) == 0:
                return exit_function(f"Reference {ref!r} not found in Publications", raise_error)

    # A failed instrument insert must not leave behind a new telescope.
    try:
        with db.engine.connect() as conn:
            for table, values in rows:
                conn.execute(table.insert().values([values]))
            conn.commit()
    except sqlalchemy.exc.IntegrityError:
        msg = f"Could not ingest telescope {telescope}, instrument {instrument}, mode {mode}"
        return exit_function(msg, raise_error)

    logger.info("Ingested %d new entries for telescope %s", len(rows), telescope)


def get_db_instrument(db, instrument=None, mode=None, telescope=None):
    """
    Retrieve instrument from the database

    Parameters
    ----------
    db : astrodbkit.astrodb.Database
        Database object created by astrodbkit
    instrument : str, optional
        Name (or substring) of the instrument
    mode : str, optional
        Observing mode
    telescope : str, optional
        Telescope name

    Returns
    -------
    one match found: tuple containing the matched
    no match or multiple matches: None
    """
    instrument_table = (
        db.query(db.Instruments)
        .filter(
            and_(
                db.Instruments.c.instrument.contains(instrument),
                db.Instruments.c.telescope.contains(telescope),
            )
        )
        .table()
    )

    if len(instrument_table) > 1: # constrain query with instrument mode
        instrument_table = (
            db.query(db.Instruments)
            .filter(
                and_(
                    db.Instruments.c.instrument.contains(instrument),
                    db.Instruments.c.mode.ilike(mode),
                    db.Instruments.c.telescope.contains(telescope),
                )
            )
            .table()
        )

    if len(instrument_table) == 1:
        if (
            instrument_table["instrument"][0] != instrument
            or instrument_table["mode"][0] != mode
            or instrument_table["telescope"][0] != telescope
        ):
            msg = (
                f"Instrument {instrument} with mode {mode} and telescope {telescope} "
                f"matched to {instrument_table['instrument'][0]}-{instrument_table['mode'][0]}-{instrument_table['telescope'][0]}. "
            )
            logger.warning(msg) 

        return (
            instrument_table["instrument"][0],
            instrument_table["mode"][0],
            instrument_table["telescope"][0],
        )

    if len(instrument_table) == 0:
        msg = f"{telescope}-{instrument}-{mode}, not found in database. Please add it to the Instruments table."
    else:
        msg = f"Multiple matches found for {telescope}-{instrument}-{mode}. Please check the Instruments table."

    exit_function(msg, raise_error=True, return_value=None)

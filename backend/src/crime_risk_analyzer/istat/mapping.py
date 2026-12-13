"""Table of TERMINUS hazards -> ISTAT item (#345, spec 4.2 / D3).

One row for each of the 155 hazards of the ontology. ``istat_item`` is the code of
the item of the ISTAT 73_67 dataset (``None`` = no adequate item, even when the
overlap is only partial); ``match_kind`` says how the item relates to the risk:

- ``exact``: the item is the same crime;
- ``broader``: the item includes the risk and more (e.g. "furti" for "furto di
  rame");
- ``narrower``: the item covers only a part of the risk.

``break_2016``: the item is touched by the decriminalisation of d.lgs. 7/2016, so
the ten-year variation is not computed. It repeats the field of the item in the
catalog (:mod:`~crime_risk_analyzer.istat.catalog`, #353), which is the source of
``BREAK_ITEMS_2016``; a test forces the two to coincide. No sum of items.

Transcribed from the reviewed draft (sheet "Mappatura"), in the style of
``sparql_module/osm_mapping.py``. The counts fixed in
``tests/istat/test_mapping.py`` (mapped rows, matches, distinct items) are not
enough: moving a hazard between two items with the same match leaves them
unchanged. That is why the same file also fixes the hazards per item, which
catches the move; only the swap of two hazards between two items stays invisible
to the counts, covered where needed by targeted tests. **To be verified by the
user before the merge (D3).**
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

__all__ = ["HAZARD_MAPPING", "HazardMapping", "MatchKind"]

#: Relation between the ISTAT item and the risk (D3).
MatchKind = Literal["exact", "broader", "narrower"]


@dataclass(frozen=True)
class HazardMapping:
    """Link of a hazard to an ISTAT item (or its absence)."""

    istat_item: str | None
    match_kind: MatchKind | None
    break_2016: bool
    note: str


#: TERMINUS hazard (real identifier) -> link to the ISTAT item.
HAZARD_MAPPING: dict[str, HazardMapping] = {
    "Theft_of_ancient_artifacts": HazardMapping(
        istat_item="ARTTHEF",
        match_kind="exact",
        break_2016=False,
        note="La voce ISTAT comprende il materiale archeologico.",
    ),
    "Theft_of_works_of_art": HazardMapping(
        istat_item="ARTTHEF",
        match_kind="exact",
        break_2016=False,
        note="",
    ),
    "Purse_snatching": HazardMapping(
        istat_item="BAGTHEF",
        match_kind="exact",
        break_2016=False,
        note="",
    ),
    "Bank_robbery": HazardMapping(
        istat_item="BANKROB",
        match_kind="exact",
        break_2016=False,
        note="",
    ),
    "Cyber_attack": HazardMapping(
        istat_item="CYBERCRIM",
        match_kind="exact",
        break_2016=False,
        note="",
    ),
    "Post_office_robbery": HazardMapping(
        istat_item="POSTROB",
        match_kind="exact",
        break_2016=False,
        note="",
    ),
    "Store_robbery": HazardMapping(
        istat_item="SHOPROB",
        match_kind="exact",
        break_2016=False,
        note="",
    ),
    "Mugging": HazardMapping(
        istat_item="STREETROB",
        match_kind="exact",
        break_2016=False,
        note="Aggressione a scopo di furto in strada = rapina in pubblica via.",
    ),
    "Vehicle_Theft": HazardMapping(
        istat_item="CARTHEF",
        match_kind="narrower",
        break_2016=False,
        note="ISTAT conta solo le autovetture: la voce copre una parte del rischio (esclusi moto, ciclomotori, mezzi pesanti).",  # noqa: E501 — note kept in full from the draft
    ),
    "Property_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="narrower",
        break_2016=True,
        note="Dal 2016 il danneggiamento semplice non è più reato: ISTAT conta solo quello aggravato.",  # noqa: E501 — note kept in full from the draft
    ),
    "Vandalism": HazardMapping(
        istat_item="DAMAGE",
        match_kind="narrower",
        break_2016=True,
        note="Dal 2016 il danneggiamento semplice non è più reato: ISTAT conta solo quello aggravato.",  # noqa: E501 — note kept in full from the draft
    ),
    "Infrastructure_fire": HazardMapping(
        istat_item="ARSON",
        match_kind="broader",
        break_2016=False,
        note="",
    ),
    "Explosive_attack": HazardMapping(
        istat_item="ATTACK",
        match_kind="broader",
        break_2016=False,
        note="",
    ),
    "Terrorist_attack": HazardMapping(
        istat_item="ATTACK",
        match_kind="broader",
        break_2016=False,
        note='Esiste anche "omicidi a scopo terroristico", ma solo per gli omicidi consumati.',  # noqa: E501 — note kept in full from the draft
    ),
    "Harm": HazardMapping(
        istat_item="CULPINJU",
        match_kind="broader",
        break_2016=False,
        note="Lesioni dolose; non comprende le percosse.",
    ),
    "Viewer_aggression": HazardMapping(
        istat_item="CULPINJU",
        match_kind="broader",
        break_2016=False,
        note='Alternativa: "percosse". Da decidere.',
    ),
    "CyberHazard": HazardMapping(
        istat_item="CYBERCRIM",
        match_kind="broader",
        break_2016=False,
        note="",
    ),
    "Cyber_hazard": HazardMapping(
        istat_item="CYBERCRIM",
        match_kind="broader",
        break_2016=False,
        note="",
    ),
    "Branch_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Building_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Cinema_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_in_hospital": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_in_the_bathing_establishment": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_in_the_building": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_in_the_school": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_in_the_warehouse": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_electrical_substation": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_fuel_tanks": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_furniture": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_overhead_lines": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_pharmacy": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_railway_trains": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_refuelling_column": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_archaeological_site": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_business_premises": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_forest_area": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_freeway_artery": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_goods": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_jetty": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_monument": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_movie_theater": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_museum": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_public_space": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_shopping_center": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_stopping_area": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_storage_tank": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_the_water_system": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Damage_to_works_of_art": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Equipment_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Helicopter_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Lighthouse_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Pipeline_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Platform_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Power_plant_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Railway_station_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Silo_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Store_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Structure_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Transportation_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Vegetation_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Vehicle_damage": HazardMapping(
        istat_item="DAMAGE",
        match_kind="broader",
        break_2016=True,
        note="Totale danneggiamenti (voce più ampia del rischio).",
    ),
    "Incendiary_attack": HazardMapping(
        istat_item="DAMARS",
        match_kind="broader",
        break_2016=False,
        note='Alternativa: "attentati". Da decidere.',
    ),
    "Forest_fire_anthropic": HazardMapping(
        istat_item="FOREARS",
        match_kind="broader",
        break_2016=False,
        note="La voce ISTAT comprende anche gli incendi boschivi colposi.",
    ),
    "Child_kidnapping": HazardMapping(
        istat_item="KIDNAPP",
        match_kind="broader",
        break_2016=False,
        note="Sequestri di persona, non solo di minori.",
    ),
    "Customer_robbery": HazardMapping(
        istat_item="ROBBER",
        match_kind="broader",
        break_2016=False,
        note="Rapina ai clienti: luogo non specificato, si usa il totale rapine.",
    ),
    "Pharmacy_robbery": HazardMapping(
        istat_item="ROBBER",
        match_kind="broader",
        break_2016=False,
        note="Totale rapine: nello SDI le farmacie sono un luogo separato dagli esercizi commerciali.",  # noqa: E501 — note carries the source
    ),
    "Robbery_at_the_jewelry_store": HazardMapping(
        istat_item="SHOPROB",
        match_kind="broader",
        break_2016=False,
        note="Rapine in esercizi commerciali, non solo gioiellerie.",
    ),
    "Robbery_at_the_mall": HazardMapping(
        istat_item="SHOPROB",
        match_kind="broader",
        break_2016=False,
        note="",
    ),
    "Robbery_in_the_cinema": HazardMapping(
        istat_item="ROBBER",
        match_kind="broader",
        break_2016=False,
        note="Totale rapine: nello SDI locali ed esercizi pubblici sono un luogo separato dagli esercizi commerciali.",  # noqa: E501 — note carries the source
    ),
    "Tobacconist's_shop_robbery": HazardMapping(
        istat_item="ROBBER",
        match_kind="broader",
        break_2016=False,
        note="Totale rapine per prudenza: non e' provato che lo SDI conti le tabaccherie fra gli esercizi commerciali.",  # noqa: E501 — note carries the source
    ),
    "Jewelry_theft": HazardMapping(
        istat_item="SHOPTHEF",
        match_kind="broader",
        break_2016=False,
        note="Furti in esercizi commerciali, non solo gioiellerie.",
    ),
    "Traveler_robbery": HazardMapping(
        istat_item="STREETROB",
        match_kind="broader",
        break_2016=False,
        note="Rapina al viaggiatore: la voce più vicina è la rapina in pubblica via.",
    ),
    "ATM_removal": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Banknote_acceptor_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Building_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Copper_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Drug_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Electricity_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Equipment_removal": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Equipment_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Fuel_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Fuel_theft_from_tanks": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Helicopter_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Pipeline_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Property_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "School_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Spare_part_theft": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_at_the_refinery_jetty": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_in_hospital": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_in_the_bathing_establishment": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_in_the_warehouse": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_of_drug_vending_machine": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_of_furniture": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_of_gas_cylinders": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_of_goods": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_of_pyrotechnic_material": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Theft_structure_pieces": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Water_theft_from_pipelines": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Water_theft_from_silo": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "Weapon_subtraction": HazardMapping(
        istat_item="THEFT",
        match_kind="broader",
        break_2016=False,
        note="Totale furti: la voce ISTAT non distingue questo tipo di furto.",
    ),
    "ATM_out_of_service": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Absence_of_concession": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Blocking_access_to_the_hospital": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Blocking_of_the_road_in_front_of_the_building": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Building_collapse": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Child_abuse": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Maltrattamenti non pubblicati in 73_67; le voci sui minori sono solo di natura sessuale.",  # noqa: E501 — note kept in full from the draft
    ),
    "Citizen_protest_over_the_proximity_of_the_gas_station_to_homes": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Counterfeit_fuel": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Frode in commercio: nessuna voce ISTAT corrispondente.",
    ),
    "Counterfeiting_of_documents": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Falso documentale non censito in 73_67.",
    ),
    "Counterfeiting_of_foodstuffs": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Sovrapposizione solo parziale con la contraffazione di marchi: non mappato.",  # noqa: E501 — note kept in full from the draft
    ),
    "Crime_explosion": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Rischio generico: il totale dei delitti entra solo come cornice del luogo (D10), non come voce del rischio.",  # noqa: E501 — note kept in full from the draft
    ),
    "Demonstration_in_front_of_the_building": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Demonstration_with_occupation_of_the_tracks": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Distribution_system_out_of_service": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Drone_overflight_and_crash": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Drone_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Nessuna voce ISTAT adeguata.",
    ),
    "Electrical_substation_out_of_service": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Exposure_to_biological_agent": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Gas_station_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Hawker_not_going_to_the_market": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Health_personnel_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Interruption_of_supply": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Landslide": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Occupation_of_the_highway_artery_to_hinder_the_movement_of_vehicles": HazardMapping(  # noqa: E501 - real TERMINUS identifier
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Omission_of_maintenance": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Out_of_service_self-service": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Out_of_service_ticket_office": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Peddlers_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Power_line_out_of_order": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Power_plant_out_of_service": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Prisoner_escape": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Release_of_foreign_substances_into_the_tanks": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Release_of_hazardous_substances_into_pipelines": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "School_dispersion": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Spectator_with_counterfeit_ticket": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Sovrapposizione solo parziale con le truffe: non mappato.",
    ),
    "Spread_of_pathogenic_germs": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Traveller_with_counterfeit_ticket": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Sovrapposizione solo parziale con le truffe: non mappato.",
    ),
    "Unauthorised_strike_by_refinery_employees": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorised_strike_of_prison_staff": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_employee_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_healt_personnel_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_strike_by_cinema_staff": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_strike_of_railway_personnel": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_strike_of_school_personnel": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_strike_of_the_forest_ranger": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_strike_of_transportation_company_employees": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unauthorized_workers_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unexcused_absence_of_employees": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Unexcused_absence_of_staff": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Violent_prisoner_revolt": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Waiting_for_the_return_of_the_helicopter": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Water_contamination": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Water_poisoning": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="Avvelenamento di acque non censito in 73_67.",
    ),
    "Water_purification_plant_not_functioning": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
    "Workers_strike": HazardMapping(
        istat_item=None,
        match_kind=None,
        break_2016=False,
        note="",
    ),
}

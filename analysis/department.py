"""The department this repository describes, and what differs between departments.

Met department 10, Egyptian Art. Its records are documented by place and time rather than by culture and
classification: Culture and Classification are empty for every object, while Period (100 %), Dynasty (83 %),
Reign (41 %), Region and Subregion (about 70 %), Excavation (60 %) and Locus (27 %) are rich, many from the
Museum's own excavations (Lisht, Deir el-Bahri, Malqata, Thebes). So "where" is Region > Subregion > Locus, "when"
is Period > Dynasty > Reign, and objects are grouped by period where other departments group by classification.
"""
from __future__ import annotations

import os

ID = int(os.environ.get("MET_DEPARTMENT_ID", 10))
NAME = os.environ.get("MET_DEPARTMENT", "Egyptian Art")
SLUG = f"dept{ID}"
SHORT = "Met Egyptian Art"

# CSV columns (Open Access CSV) and API fields for place and time, from the general to the particular
PLACE_CSV = ["Region", "Subregion", "Locus"]          # "Upper Egypt, Thebes" > "Deir el-Bahri" > "Tomb of Meketre"
PLACE_API = ["region", "subregion", "locus"]
TIME_CSV = ["Period", "Dynasty", "Reign"]             # "New Kingdom" > "Dynasty 18" > "reign of Amenhotep III"
TIME_API = ["period", "dynasty", "reign"]
GROUP_CSV, GROUP_API = "Period", "period"             # how objects are grouped in profiles (no classification here)
PROFILE_FIELDS = ["Dynasty", "Reign", "Region", "Subregion", "Excavation", "Object Date", "Dimensions", "Tags",
                  "Artist Display Name", "Object Wikidata URL", "Gallery Number"]

# words for parsing titles and media (added to what the data itself yields)
MATERIALS = {"faience", "limestone", "sandstone", "granite", "granodiorite", "quartzite", "basalt", "diorite",
             "travertine", "egyptian alabaster", "calcite", "steatite", "serpentine", "obsidian", "carnelian", "amethyst",
             "jasper", "lapis lazuli", "turquoise", "feldspar", "glass", "gold", "silver", "electrum", "bronze",
             "copper", "copper alloy", "leaded bronze", "iron", "lead", "wood", "ebony", "ivory", "bone", "linen",
             "papyrus", "cartonnage", "pottery", "clay", "mud", "mud brick", "plaster", "gesso", "stucco", "leather",
             "reed", "flint", "chert", "shell", "ostrich eggshell", "beeswax", "resin", "glazed steatite", "frit",
             "egyptian blue"}
REPRESENTATIONAL = ("statuette|statue|head|figure|figurine|relief|portrait|bust|plaque|torso|mask|group|stela|stele|"
                    "seal|scarab|scaraboid|amulet|shabti|ushabti|model|sphinx|coffin|sarcophagus|canopic jar|"
                    "ostracon|papyrus|painting|cosmetic spoon|seal impression|sealing")
PLURALS = {"shabtis": "shabti", "ushabtis": "ushabti", "scarabs": "scarab", "beads": "bead", "amulets": "amulet",
           "ostraca": "ostracon", "papyri": "papyrus", "coffins": "coffin", "stelae": "stela", "jars": "jar"}
EXAMPLE_WORDS = "scarab, shabti, faience"

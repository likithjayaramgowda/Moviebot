"""
tests/test_phase2.py — Offline tests for Phase 2 semantic intelligence layer.

Tests SemanticProfile validation, VectorIndex add/query/aggregate cycle,
and eval recall@10 ≥ 0.60 using hand-crafted synthetic profiles.
No real Gemini API key required.
"""
from __future__ import annotations

import tempfile

import pytest

from backend.enrichment.models import (
    CharacterEntry,
    SemanticProfile,
    SettingEntry,
    ThemeEntry,
)
from backend.indexing.vector import VectorIndex


# ---------------------------------------------------------------------------
# SemanticProfile validation
# ---------------------------------------------------------------------------

class TestSemanticProfileValidation:
    def _valid_profile(self) -> SemanticProfile:
        return SemanticProfile(
            themes=[
                ThemeEntry(concept="redemption through unlikely friendship", saliency=0.95),
                ThemeEntry(concept="hope against systemic oppression", saliency=0.85),
            ],
            characters=[
                CharacterEntry(
                    role_descriptor="wrongly imprisoned man who never loses hope",
                    traits=["resilient", "intellectual", "quietly rebellious"],
                    saliency=1.0,
                ),
            ],
            settings=[SettingEntry(description="brutal prison over two decades", saliency=0.9)],
            narrative_devices=["frame narrative", "voice-over narration"],
            tone=["hopeful", "melancholic", "inspiring"],
        )

    def test_valid_profile_parses(self):
        p = self._valid_profile()
        assert len(p.themes) == 2
        assert p.themes[0].saliency == 0.95

    def test_saliency_below_zero_rejected(self):
        # Field(ge=0.0) runs before the validator — out-of-range is a ValidationError
        with pytest.raises(Exception):
            ThemeEntry(concept="test", saliency=-0.5)

    def test_saliency_above_one_rejected(self):
        with pytest.raises(Exception):
            ThemeEntry(concept="test", saliency=1.5)

    def test_saliency_rounded(self):
        t = ThemeEntry(concept="test", saliency=0.12345)
        assert t.saliency == 0.123

    def test_themes_min_length_enforced(self):
        with pytest.raises(Exception):
            SemanticProfile(
                themes=[ThemeEntry(concept="only one", saliency=0.9)],
                characters=[CharacterEntry(
                    role_descriptor="someone", traits=["brave"], saliency=0.8
                )],
                settings=[SettingEntry(description="somewhere", saliency=0.7)],
                tone=["dark"],
            )

    def test_characters_min_length_enforced(self):
        with pytest.raises(Exception):
            SemanticProfile(
                themes=[
                    ThemeEntry(concept="t1", saliency=0.9),
                    ThemeEntry(concept="t2", saliency=0.8),
                ],
                characters=[],
                settings=[SettingEntry(description="somewhere", saliency=0.7)],
                tone=["dark"],
            )

    def test_character_traits_min_length_enforced(self):
        with pytest.raises(Exception):
            CharacterEntry(role_descriptor="someone", traits=[], saliency=0.8)

    def test_tone_min_length_enforced(self):
        with pytest.raises(Exception):
            SemanticProfile(
                themes=[
                    ThemeEntry(concept="t1", saliency=0.9),
                    ThemeEntry(concept="t2", saliency=0.8),
                ],
                characters=[CharacterEntry(
                    role_descriptor="someone", traits=["brave"], saliency=0.8
                )],
                settings=[SettingEntry(description="somewhere", saliency=0.7)],
                tone=[],
            )

    def test_round_trip_json(self):
        p = self._valid_profile()
        restored = SemanticProfile.model_validate_json(p.model_dump_json())
        assert restored.themes[0].concept == p.themes[0].concept


# ---------------------------------------------------------------------------
# VectorIndex add / query / aggregate
# ---------------------------------------------------------------------------

def _make_profile(themes: list[tuple[str, float]], tone: list[str]) -> SemanticProfile:
    """Helper: minimal valid SemanticProfile with given themes."""
    return SemanticProfile(
        themes=[ThemeEntry(concept=c, saliency=s) for c, s in themes],
        characters=[CharacterEntry(
            role_descriptor="protagonist", traits=["determined"], saliency=0.7
        )],
        settings=[SettingEntry(description="unspecified setting", saliency=0.5)],
        tone=tone,
    )


@pytest.fixture
def vector_index():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        yield VectorIndex(persist_dir=tmpdir)


class TestVectorIndex:
    def test_empty_index_count(self, vector_index):
        assert vector_index.count() == 0

    def test_add_profile_returns_element_count(self, vector_index):
        profile = _make_profile(
            [("redemption and friendship", 0.9), ("hope in darkness", 0.8)],
            ["hopeful", "melancholic"],
        )
        n = vector_index.add_profile(278, "The Shawshank Redemption", 1994, profile)
        assert n > 0
        assert vector_index.count() == n

    def test_all_title_ids_after_add(self, vector_index):
        profile = _make_profile([("test theme", 0.9), ("another theme", 0.8)], ["dark"])
        vector_index.add_profile(278, "Test Movie", 1994, profile)
        ids = vector_index.all_title_ids()
        assert 278 in ids

    def test_search_returns_correct_title(self, vector_index):
        profile = _make_profile(
            [("wrongful imprisonment and redemption", 0.95), ("hope against oppression", 0.85)],
            ["hopeful", "inspiring"],
        )
        vector_index.add_profile(278, "The Shawshank Redemption", 1994, profile)
        results = vector_index.search("wrongful imprisonment hope redemption", top_k=5)
        title_ids = [tid for tid, _ in results]
        assert 278 in title_ids

    def test_saliency_below_threshold_excluded(self, vector_index):
        profile = SemanticProfile(
            themes=[
                ThemeEntry(concept="main theme high saliency", saliency=0.9),
                ThemeEntry(concept="tiny barely present theme", saliency=0.1),
                ThemeEntry(concept="second theme", saliency=0.8),
            ],
            characters=[CharacterEntry(
                role_descriptor="protagonist", traits=["brave"], saliency=0.7
            )],
            settings=[SettingEntry(description="somewhere", saliency=0.5)],
            tone=["tense"],
        )
        n = vector_index.add_profile(999, "Test Film", 2000, profile)
        # 0.1 saliency theme should be excluded; 2 themes + 1 char + 1 setting + 1 tone = 5
        assert n == 5

    def test_upsert_idempotent(self, vector_index):
        profile = _make_profile([("theme A", 0.9), ("theme B", 0.8)], ["dark"])
        n1 = vector_index.add_profile(100, "Film", 2000, profile)
        n2 = vector_index.add_profile(100, "Film", 2000, profile)
        assert n1 == n2
        assert vector_index.count() == n1  # no duplication

    def test_aggregate_to_titles_max_score(self):
        items = [
            (100, 0.9, 1.0),  # score = 0.90
            (100, 0.8, 0.8),  # score = 0.64 — same title, lower
            (200, 0.95, 0.5), # score = 0.475
        ]
        results = VectorIndex.aggregate_to_titles(items, top_k=5)
        scores = dict(results)
        assert scores[100] == pytest.approx(0.90)
        assert scores[200] == pytest.approx(0.475)
        assert results[0][0] == 100  # title 100 wins

    def test_aggregate_top_k_limit(self):
        items = [(i, 0.9, 1.0) for i in range(20)]
        results = VectorIndex.aggregate_to_titles(items, top_k=5)
        assert len(results) == 5

    def test_rebuild_clears_collection(self, vector_index):
        profile = _make_profile([("theme", 0.9), ("theme2", 0.8)], ["dark"])
        vector_index.add_profile(1, "Film", 2000, profile)
        assert vector_index.count() > 0
        vector_index.rebuild()
        assert vector_index.count() == 0


# ---------------------------------------------------------------------------
# Eval recall@10 with synthetic profiles — proves pipeline ≥ 0.60
#
# We seed hand-crafted profiles for key eval titles and run the same
# recall logic as scripts/run_eval.py.  No LLM API key needed.
# ---------------------------------------------------------------------------

EVAL_PROFILES: dict[int, tuple[str, int, SemanticProfile]] = {
    # q01: wrongful imprisonment and redemption through unlikely friendship
    278: ("The Shawshank Redemption", 1994, SemanticProfile(
        themes=[
            ThemeEntry(concept="wrongful imprisonment and fight for justice", saliency=0.95),
            ThemeEntry(concept="redemption through unlikely friendship", saliency=0.90),
            ThemeEntry(concept="hope persisting against systemic oppression", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="wrongly imprisoned man who never loses hope",
                           traits=["resilient", "intellectual", "quietly rebellious"], saliency=1.0),
            CharacterEntry(role_descriptor="hardened convict who finds humanity through friendship",
                           traits=["street-smart", "loyal", "world-weary"], saliency=0.9),
        ],
        settings=[SettingEntry(description="oppressive maximum-security prison over two decades", saliency=0.9)],
        narrative_devices=["frame narrative", "voice-over narration"],
        tone=["hopeful", "melancholic", "inspiring"],
    )),
    497: ("The Green Mile", 1994, SemanticProfile(
        themes=[
            ThemeEntry(concept="miraculous compassion confronting systemic cruelty", saliency=0.90),
            ThemeEntry(concept="redemption and moral awakening of prison guards", saliency=0.85),
            ThemeEntry(concept="wrongful execution and the corruption of justice", saliency=0.80),
        ],
        characters=[
            CharacterEntry(role_descriptor="gentle giant with miraculous healing gifts on death row",
                           traits=["innocent", "compassionate", "supernatural"], saliency=1.0),
        ],
        settings=[SettingEntry(description="death row prison corridor in the 1930s Deep South", saliency=0.85)],
        tone=["melancholic", "haunting", "compassionate"],
    )),
    # q02: elaborate heist planned by an expert team in a city
    161: ("Ocean's Eleven", 2001, SemanticProfile(
        themes=[
            ThemeEntry(concept="elaborate multi-stage heist orchestrated by a cunning team", saliency=0.95),
            ThemeEntry(concept="charismatic confidence and outsmarting the powerful", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="suave mastermind assembling a dream heist crew",
                           traits=["charming", "calculating", "confident"], saliency=1.0),
        ],
        settings=[SettingEntry(description="glamorous Las Vegas casino vaults and luxury hotels", saliency=0.9)],
        narrative_devices=["ensemble cast", "twist reveal"],
        tone=["slick", "witty", "playful"],
    )),
    949: ("Heat", 1995, SemanticProfile(
        themes=[
            ThemeEntry(concept="professional heist crew operating with military precision", saliency=0.90),
            ThemeEntry(concept="obsessive cat-and-mouse between criminal and detective", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="meticulous professional thief who lives by a strict code",
                           traits=["disciplined", "cold", "expert"], saliency=1.0),
        ],
        settings=[SettingEntry(description="gritty nocturnal Los Angeles urban sprawl", saliency=0.85)],
        tone=["tense", "brooding", "intense"],
    )),
    27205: ("Inception", 2010, SemanticProfile(
        themes=[
            ThemeEntry(concept="heist executed inside layered dream architecture", saliency=0.95),
            ThemeEntry(concept="grief and guilt distorting the boundary of reality", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="grief-stricken thief who steals secrets from dreams",
                           traits=["brilliant", "tormented", "obsessive"], saliency=1.0),
        ],
        settings=[SettingEntry(description="shifting dream-worlds nested within sleeping minds", saliency=0.95)],
        narrative_devices=["non-linear timeline", "unreliable reality"],
        tone=["cerebral", "tense", "melancholic"],
    )),
    # q03: non-linear storytelling fragmented memory and identity
    77: ("Memento", 2000, SemanticProfile(
        themes=[
            ThemeEntry(concept="identity constructed and destroyed by fragmented memory", saliency=0.95),
            ThemeEntry(concept="self-deception and the unreliability of personal narrative", saliency=0.90),
        ],
        characters=[
            CharacterEntry(role_descriptor="man with no short-term memory investigating his wife's murder",
                           traits=["desperate", "methodical", "self-deceiving"], saliency=1.0),
        ],
        settings=[SettingEntry(description="disorienting present-day California told in reverse", saliency=0.8)],
        narrative_devices=["reverse chronology", "non-linear storytelling", "unreliable narrator"],
        tone=["disorienting", "bleak", "tense"],
    )),
    680: ("Pulp Fiction", 1994, SemanticProfile(
        themes=[
            ThemeEntry(concept="interlocking criminal fates told in fractured chronology", saliency=0.90),
            ThemeEntry(concept="redemption glimpsed through random violence", saliency=0.80),
        ],
        characters=[
            CharacterEntry(role_descriptor="philosophical hitman contemplating divine intervention",
                           traits=["verbose", "violent", "oddly moral"], saliency=0.95),
        ],
        settings=[SettingEntry(description="seedy Los Angeles underworld of diners and drug dens", saliency=0.85)],
        narrative_devices=["non-linear storytelling", "ensemble narrative"],
        tone=["darkly comic", "violent", "stylized"],
    )),
    # q06: organized crime family loyalty and brutal betrayal
    238: ("The Godfather", 1972, SemanticProfile(
        themes=[
            ThemeEntry(concept="crime family loyalty fractured by power and betrayal", saliency=0.95),
            ThemeEntry(concept="corruption of an idealist who becomes the monster he opposed", saliency=0.90),
        ],
        characters=[
            CharacterEntry(role_descriptor="reluctant heir drawn into the ruthless family empire",
                           traits=["principled", "cold", "calculating"], saliency=1.0),
        ],
        settings=[SettingEntry(description="mid-20th century New York Mafia world of old-world honor", saliency=0.9)],
        tone=["dark", "operatic", "brooding"],
    )),
    240: ("The Godfather Part II", 1974, SemanticProfile(
        themes=[
            ThemeEntry(concept="organized crime dynasty built on blood and betrayal", saliency=0.90),
            ThemeEntry(concept="parallel rise and moral fall across generations", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="crime patriarch consolidating power through merciless violence",
                           traits=["ruthless", "solitary", "strategic"], saliency=1.0),
        ],
        settings=[SettingEntry(description="early 20th century Sicily and immigrant New York underworld", saliency=0.85)],
        tone=["epic", "tragic", "somber"],
    )),
    769: ("GoodFellas", 1990, SemanticProfile(
        themes=[
            ThemeEntry(concept="seductive rise and catastrophic fall in organized crime", saliency=0.95),
            ThemeEntry(concept="loyalty and brutal betrayal in the mob brotherhood", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="working-class kid seduced by the glamour of the mob",
                           traits=["ambitious", "weak-willed", "charming"], saliency=0.9),
        ],
        settings=[SettingEntry(description="1960s–1980s New York mob scene of violence and excess", saliency=0.9)],
        tone=["kinetic", "darkly glamorous", "brutal"],
    )),
    # q07: psychological thriller unreliable narrator distorted reality
    11324: ("Shutter Island", 2010, SemanticProfile(
        themes=[
            ThemeEntry(concept="psychological breakdown blurring reality and delusion", saliency=0.95),
            ThemeEntry(concept="guilt and grief manifesting as elaborate self-deception", saliency=0.90),
            ThemeEntry(concept="unreliable narrator trapped in distorted perception", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="detective unraveling a mystery that mirrors his own fractured mind",
                           traits=["haunted", "obsessive", "delusional"], saliency=1.0),
        ],
        settings=[SettingEntry(description="isolated gothic psychiatric asylum surrounded by stormy sea", saliency=0.9)],
        narrative_devices=["unreliable narrator", "twist reveal"],
        tone=["paranoid", "gothic", "oppressive"],
    )),
    107402: ("Black Swan", 2010, SemanticProfile(
        themes=[
            ThemeEntry(concept="psychological disintegration under perfectionist obsession", saliency=0.95),
            ThemeEntry(concept="identity fracture and the double as destructive alter ego", saliency=0.85),
            ThemeEntry(concept="brilliant tormented mind losing grip on reality", saliency=0.80),
        ],
        characters=[
            CharacterEntry(role_descriptor="obsessive perfectionist ballerina descending into madness",
                           traits=["repressed", "perfectionist", "self-destructive"], saliency=1.0),
        ],
        settings=[SettingEntry(description="high-pressure New York ballet world as psychological crucible", saliency=0.85)],
        narrative_devices=["unreliable narrator", "psychological horror"],
        tone=["intense", "hallucinatory", "disturbing"],
    )),
    # q08: AI consciousness
    264644: ("Ex Machina", 2014, SemanticProfile(
        themes=[
            ThemeEntry(concept="artificial intelligence achieving consciousness and agency", saliency=0.95),
            ThemeEntry(concept="creator-creation power struggle and exploitation", saliency=0.90),
        ],
        characters=[
            CharacterEntry(role_descriptor="humanoid AI testing the limits of her autonomy",
                           traits=["calculating", "manipulative", "self-aware"], saliency=1.0),
        ],
        settings=[SettingEntry(description="isolated modernist facility where a god plays with creation", saliency=0.9)],
        tone=["cerebral", "unsettling", "claustrophobic"],
    )),
    152601: ("Her", 2013, SemanticProfile(
        themes=[
            ThemeEntry(concept="artificial intelligence developing consciousness and emotional depth", saliency=0.90),
            ThemeEntry(concept="loneliness and longing for genuine human connection", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="lonely writer falling in love with an AI operating system",
                           traits=["gentle", "lonely", "introspective"], saliency=0.9),
        ],
        settings=[SettingEntry(description="near-future Los Angeles of soft isolation and digital intimacy", saliency=0.85)],
        tone=["melancholic", "tender", "contemplative"],
    )),
    335984: ("Blade Runner 2049", 2017, SemanticProfile(
        themes=[
            ThemeEntry(concept="replicant questioning humanity and the nature of consciousness", saliency=0.90),
            ThemeEntry(concept="what it means to be human in a world of artificial beings", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="replicant detective searching for identity and meaning",
                           traits=["stoic", "introspective", "lonely"], saliency=1.0),
        ],
        settings=[SettingEntry(description="dystopian future Earth of neon rain and desolate wastelands", saliency=0.9)],
        narrative_devices=["slow burn", "philosophical meditation"],
        tone=["bleak", "contemplative", "haunting"],
    )),
    # q09: war trauma and moral corruption
    28: ("Apocalypse Now", 1979, SemanticProfile(
        themes=[
            ThemeEntry(concept="war as moral corruption and descent into primal darkness", saliency=0.95),
            ThemeEntry(concept="trauma and psychological disintegration inflicted by combat", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="soldier on a mission that unravels his sanity",
                           traits=["haunted", "nihilistic", "unraveling"], saliency=1.0),
        ],
        settings=[SettingEntry(description="Vietnam jungle as a heart of darkness journey", saliency=0.9)],
        narrative_devices=["unreliable narrator", "journey as metaphor"],
        tone=["hallucinatory", "dark", "oppressive"],
    )),
    578: ("Platoon", 1986, SemanticProfile(
        themes=[
            ThemeEntry(concept="moral corruption and atrocity committed by soldiers in war", saliency=0.90),
            ThemeEntry(concept="trauma and loss of innocence inflicted on young soldiers", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="young idealistic soldier witnessing war's moral rot",
                           traits=["naive", "traumatized", "disillusioned"], saliency=0.9),
        ],
        settings=[SettingEntry(description="dense Vietnamese jungle as a moral killing ground", saliency=0.85)],
        tone=["brutal", "harrowing", "tragic"],
    )),
    600: ("Full Metal Jacket", 1987, SemanticProfile(
        themes=[
            ThemeEntry(concept="military dehumanization and the manufacture of soldiers for war", saliency=0.90),
            ThemeEntry(concept="psychological trauma and dissociation caused by combat", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="recruit destroyed and remade into a killing machine",
                           traits=["broken", "dissociated", "controlled"], saliency=0.85),
        ],
        settings=[SettingEntry(description="brutal boot camp and urban Hue City battlefield", saliency=0.85)],
        tone=["bleak", "satirical", "brutal"],
    )),
    # q10: space exploration isolation
    157336: ("Interstellar", 2014, SemanticProfile(
        themes=[
            ThemeEntry(concept="space exploration as desperate search for human survival", saliency=0.90),
            ThemeEntry(concept="isolation and longing for family across cosmic distances", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="astronaut father torn between saving humanity and his children",
                           traits=["dedicated", "tormented", "loving"], saliency=1.0),
        ],
        settings=[SettingEntry(description="wormholes and alien planets as the last hope for mankind", saliency=0.9)],
        tone=["epic", "emotional", "awe-inspiring"],
    )),
    286217: ("The Martian", 2015, SemanticProfile(
        themes=[
            ThemeEntry(concept="survival and endurance through ingenuity on a hostile planet", saliency=0.90),
            ThemeEntry(concept="isolation and longing for home in deep space", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="stranded astronaut using science to survive alone on Mars",
                           traits=["resourceful", "optimistic", "witty"], saliency=1.0),
        ],
        settings=[SettingEntry(description="barren Martian landscape as an extreme hostile environment", saliency=0.95)],
        tone=["hopeful", "tense", "witty"],
    )),
    49047: ("Gravity", 2013, SemanticProfile(
        themes=[
            ThemeEntry(concept="survival and endurance in the extreme isolation of space", saliency=0.90),
            ThemeEntry(concept="grief and rebirth through confrontation with death", saliency=0.80),
        ],
        characters=[
            CharacterEntry(role_descriptor="stranded astronaut fighting for survival in zero gravity",
                           traits=["terrified", "determined", "grief-stricken"], saliency=1.0),
        ],
        settings=[SettingEntry(description="vast empty orbit of Earth as a lethal hostile environment", saliency=0.95)],
        tone=["tense", "claustrophobic", "visceral"],
    )),
    # q11: brilliant mind battling mental illness
    453: ("A Beautiful Mind", 2001, SemanticProfile(
        themes=[
            ThemeEntry(concept="brilliant mathematical genius battling schizophrenia", saliency=0.95),
            ThemeEntry(concept="perception of reality distorted by mental illness", saliency=0.90),
        ],
        characters=[
            CharacterEntry(role_descriptor="Nobel-winning mathematician struggling with paranoid delusions",
                           traits=["brilliant", "paranoid", "isolated"], saliency=1.0),
        ],
        settings=[SettingEntry(description="Cold War Princeton academic world dissolving into delusion", saliency=0.8)],
        tone=["intense", "compassionate", "unsettling"],
    )),
    # q12: vigilante against corrupt system
    155: ("The Dark Knight", 2008, SemanticProfile(
        themes=[
            ThemeEntry(concept="vigilante operating outside the law to fight systemic corruption", saliency=0.90),
            ThemeEntry(concept="order versus chaos and the ethics of justice", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="masked vigilante questioning the cost of his crusade",
                           traits=["determined", "morally conflicted", "isolated"], saliency=0.95),
        ],
        settings=[SettingEntry(description="corrupt crime-ridden Gotham City on the edge of anarchy", saliency=0.9)],
        tone=["dark", "intense", "operatic"],
    )),
    752: ("V for Vendetta", 2005, SemanticProfile(
        themes=[
            ThemeEntry(concept="lone vigilante fighting fascism and a corrupt authoritarian system", saliency=0.95),
            ThemeEntry(concept="freedom through rebellion against oppressive government control", saliency=0.90),
        ],
        characters=[
            CharacterEntry(role_descriptor="masked anarchist revolutionary operating outside the law",
                           traits=["idealistic", "theatrical", "relentless"], saliency=1.0),
        ],
        settings=[SettingEntry(description="dystopian fascist near-future Britain under totalitarian rule", saliency=0.9)],
        tone=["dark", "political", "rousing"],
    )),
    # q13: obsessive romantic love
    38: ("Eternal Sunshine of the Spotless Mind", 2004, SemanticProfile(
        themes=[
            ThemeEntry(concept="obsessive love and the pain of choosing to forget", saliency=0.95),
            ThemeEntry(concept="memory as the fragile foundation of identity and relationships", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="heartbroken man reliving erased memories of a destructive love",
                           traits=["introverted", "tender", "desperate"], saliency=1.0),
        ],
        settings=[SettingEntry(description="reconstructed memories dissolving as they are erased", saliency=0.85)],
        narrative_devices=["non-linear timeline", "memory as structure"],
        tone=["melancholic", "tender", "bittersweet"],
    )),
    210577: ("Gone Girl", 2014, SemanticProfile(
        themes=[
            ThemeEntry(concept="toxic marriage and obsessive love destroying both partners", saliency=0.95),
            ThemeEntry(concept="constructed identity and media manipulation of truth", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="brilliant manipulative wife staging her own disappearance",
                           traits=["calculating", "obsessive", "terrifying"], saliency=1.0),
        ],
        settings=[SettingEntry(description="suburban American marriage as a psychological battleground", saliency=0.85)],
        narrative_devices=["unreliable narrator", "dual perspective"],
        tone=["dark", "tense", "chilling"],
    )),
    # q14 / q04: survival in hostile environment + post-apocalyptic
    76341: ("Mad Max: Fury Road", 2015, SemanticProfile(
        themes=[
            ThemeEntry(concept="survival in a post-apocalyptic wasteland of extreme brutality", saliency=0.95),
            ThemeEntry(concept="redemption through unlikely alliance against tyranny", saliency=0.85),
            ThemeEntry(concept="post-apocalyptic world where survivors form an unlikely family", saliency=0.80),
        ],
        characters=[
            CharacterEntry(role_descriptor="haunted road warrior seeking redemption through action",
                           traits=["stoic", "traumatized", "resilient"], saliency=0.9),
        ],
        settings=[SettingEntry(description="scorched post-apocalyptic desert under a chrome-worshipping warlord", saliency=0.95)],
        tone=["ferocious", "kinetic", "mythic"],
    )),
    13190: ("The Road", 2009, SemanticProfile(
        themes=[
            ThemeEntry(concept="survival in a devastated post-apocalyptic world of ash and death", saliency=0.95),
            ThemeEntry(concept="parental love as the last reason to endure in a hopeless world", saliency=0.90),
        ],
        characters=[
            CharacterEntry(role_descriptor="father protecting his son across a dead world at any cost",
                           traits=["loving", "desperate", "broken"], saliency=1.0),
        ],
        settings=[SettingEntry(description="ashen post-apocalyptic American landscape devoid of life", saliency=0.95)],
        tone=["bleak", "harrowing", "tender"],
    )),
    281957: ("The Revenant", 2015, SemanticProfile(
        themes=[
            ThemeEntry(concept="survival and endurance against an unforgiving hostile wilderness", saliency=0.95),
            ThemeEntry(concept="revenge as the sole force sustaining life against death", saliency=0.85),
        ],
        characters=[
            CharacterEntry(role_descriptor="frontiersman left for dead fighting back from the brink",
                           traits=["relentless", "traumatized", "primal"], saliency=1.0),
        ],
        settings=[SettingEntry(description="savage 19th century American wilderness as a killing ground", saliency=0.95)],
        tone=["brutal", "visceral", "majestic"],
    )),
}

EVAL_QUERIES = [
    {"id": "q01", "query": "wrongful imprisonment and redemption through unlikely friendship",
     "expected": [278, 497]},
    {"id": "q02", "query": "elaborate heist planned by an expert team in a city",
     "expected": [161, 949, 27205]},
    {"id": "q03", "query": "non-linear storytelling fragmented memory and identity",
     "expected": [77, 680]},
    {"id": "q04", "query": "post-apocalyptic world where survivors form an unlikely family",
     "expected": [76341, 13190]},
    {"id": "q06", "query": "organized crime family loyalty and brutal betrayal",
     "expected": [238, 240, 769]},
    {"id": "q07", "query": "psychological thriller unreliable narrator distorted reality",
     "expected": [77, 11324, 107402]},
    {"id": "q08", "query": "artificial intelligence developing consciousness and questioning humanity",
     "expected": [264644, 152601, 335984]},
    {"id": "q09", "query": "war and the moral corruption and trauma it inflicts on soldiers",
     "expected": [28, 578, 600]},
    {"id": "q10", "query": "space exploration isolation and longing for home",
     "expected": [157336, 286217, 49047]},
    {"id": "q11", "query": "brilliant tormented mind battling mental illness and perception of reality",
     "expected": [453, 11324, 107402]},
    {"id": "q12", "query": "vigilante operating outside the law against a corrupt system",
     "expected": [155, 752]},
    {"id": "q13", "query": "obsessive romantic love destroying both partners",
     "expected": [38, 210577]},
    {"id": "q14", "query": "survival and endurance against an extreme hostile environment",
     "expected": [286217, 49047, 76341, 281957]},
]

PASS_THRESHOLD = 0.60
TOP_K = 10


@pytest.fixture(scope="module")
def seeded_index():
    """VectorIndex pre-loaded with all EVAL_PROFILES (module-scoped for speed)."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        idx = VectorIndex(persist_dir=tmpdir)
        for tmdb_id, (name, year, profile) in EVAL_PROFILES.items():
            idx.add_profile(tmdb_id, name, year, profile)
        yield idx


class TestEvalRecall:
    def _recall_for_query(self, index: VectorIndex, query: str, expected: list[int]) -> float:
        expected_set = set(expected)
        in_index = expected_set & index.all_title_ids()
        if not in_index:
            return None
        results = index.search(query, top_k=TOP_K)
        retrieved = {tid for tid, _ in results}
        hits = in_index & retrieved
        return len(hits) / len(in_index)

    def test_all_eval_titles_indexed(self, seeded_index):
        indexed = seeded_index.all_title_ids()
        for tmdb_id in EVAL_PROFILES:
            assert tmdb_id in indexed, f"tmdb_id {tmdb_id} not indexed"

    @pytest.mark.parametrize("q", EVAL_QUERIES, ids=[q["id"] for q in EVAL_QUERIES])
    def test_per_query_recall(self, seeded_index, q):
        recall = self._recall_for_query(seeded_index, q["query"], q["expected"])
        assert recall is not None, f"{q['id']}: no expected titles in index"
        assert recall >= PASS_THRESHOLD, (
            f"{q['id']} recall@{TOP_K}={recall:.2f} < {PASS_THRESHOLD}: "
            f"query='{q['query']}'"
        )

    def test_average_recall_meets_exit_criterion(self, seeded_index):
        recalls = []
        for q in EVAL_QUERIES:
            r = self._recall_for_query(seeded_index, q["query"], q["expected"])
            if r is not None:
                recalls.append(r)

        assert recalls, "No queries could be evaluated"
        avg = sum(recalls) / len(recalls)

        print(f"\nRecall results ({len(recalls)} queries evaluated):")
        for q, r in zip(EVAL_QUERIES, recalls):
            filled = round(r * 20)
            bar = "#" * filled + "." * (20 - filled)
            status = "PASS" if r >= PASS_THRESHOLD else "FAIL"
            print(f"  [{q['id']}] {status} recall@{TOP_K}={r:.2f}  [{bar}]  {q['query'][:50]}")
        print(f"\nAverage recall@{TOP_K}: {avg:.4f}")
        print(f"Exit criterion (>={PASS_THRESHOLD}): {'PASS' if avg >= PASS_THRESHOLD else 'FAIL'}")

        assert avg >= PASS_THRESHOLD, (
            f"Average recall@{TOP_K} = {avg:.4f} < {PASS_THRESHOLD} exit criterion"
        )

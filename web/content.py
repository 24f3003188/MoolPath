"""Words on the site. Facts about the sample case are computed from its saved result."""
import json
from pathlib import Path

from checker.appeal import affected

SAMPLE = json.loads((Path(__file__).parent.parent / "app/example/result.json").read_text(encoding="utf8"))
HIT = affected(SAMPLE["links"])
ERRORS, PARAGRAPHS, IN_DOUBT = len(SAMPLE["findings"]), len(SAMPLE["appeal"]), len(HIT)
LOAD = [len(HIT[p]["errors"]) if p in HIT else 0 for p in range(PARAGRAPHS)]
TYPES = 7
SAMPLE_NOTE = "From the sample case, which is made up to show how the checker works."


def reach(error):
    """Appeal paragraphs (from 1) that fall with one error: directly, then by knock-on."""
    only = affected(SAMPLE["links"], set(range(ERRORS)) - {error})
    return ([p + 1 for p in sorted(only) if only[p]["level"] == 1],
            [p + 1 for p in sorted(only) if only[p]["level"] > 1])


def listed(numbers):
    words = [str(n) for n in numbers]
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


REPO = "https://github.com/24f3003188/MoolPath"  # no slash at the end
NAV = [("/about", "About"), ("/services", "Checks"), ("/case-studies", "Sample errors"), ("/blogs", "Blog"),
       ("/contact", "Contact")]
FOOTER = [[("/", "Home"), ("/about", "About"), ("/services", "Checks")],
          [("/case-studies", "Sample errors"), ("/blogs", "Blog"), ("/app", "Open app")],
          [("/contact", "Contact"), ("/credits", "Credits")]]

_limits = ("Moolpath misses some errors and sometimes flags wording that is fine. It reads typed Hindi and English "
           "and cannot read scans. Have someone who knows both languages confirm a finding before it goes into a filing.")
_review = ("You see the Hindi and the English side by side. Reject the finding if the translation is fair, and the "
           "appeal paragraphs it had put in doubt are cleared.")


SERVICE_PHOTOS = ["files", "writing", "signing", "courthouse", "gavel", "scales"]


def _service(slug, icon, tag, title, short, points, overview, example, matters, how):
    return dict(slug=slug, icon=f"icon{icon}.svg", photo=SERVICE_PHOTOS[icon - 1], tag=tag, title=title, short=short, points=points,
                overview=overview, example=example,
                sections=[("Why it matters", matters), ("How it is checked", how),
                          ("What you decide", _review), ("Limits", _limits)])


SERVICES = [
    _service("missing-text", 1, "Omission", "Sentences that were left out",
             "Record text with no match in the English",
             ["Whole paragraphs", "Single sentences", "Added text with no source"],
             "A dropped sentence is hard to notice because the English around it still reads well. Moolpath "
             "matches the two documents passage by passage, so the gap shows up on whichever side has it.",
             ("घटनास्थल पर बिजली का बल्ब जल रहा था।", "Left out of the English", "An electric bulb was lit at the scene."),
             "Appeals often argue that the record never mentions something. If only the translation leaves it "
             "out, that argument collapses when the other side opens the original.",
             "Code pairs up the passages and marks any without a partner. A language model then reads each pair "
             "for sentences that appear on one side only."),
    _service("flipped-negatives", 2, "Negation", "Statements that were turned around",
             "A did that became a did not",
             ["Lost negatives", "Added negatives", "Reversed findings"],
             "Hindi often puts the negative near the verb, at the end of a long sentence. If the translator "
             "misses it or adds one, the witness says the opposite of what was recorded.",
             ("वह अभियुक्त महेश को बचपन से जानता था", "he did not know the accused Mahesh from before",
              "He had known the accused Mahesh since childhood."),
             "Whether a witness knew the accused, or was even there, can depend on one small word.",
             "A language model compares each pair and has to quote the exact words on both sides. Code checks "
             "the quotes and drops any finding whose words are not in the documents."),
    _service("changed-numbers", 3, "Number", "Dates and amounts that changed",
             "Dates, sections and sums that differ",
             ["Dates and times", "Amounts and sentences", "Section numbers"],
             "A wrong digit is easy to type and easy to read past. Moolpath reads numbers in both scripts and "
             "compares them pair by pair.",
             ("दिनांक 15.03.2019", "17.03.2019", "The date in the record is 15 March 2019."),
             "Move a date by two days and the English shows a delay that never happened. A whole ground of "
             "appeal can be built on that.",
             "Code pulls the numbers out of each pair, in Devanagari and Latin digits, and lists the "
             "mismatches. A language model then judges which ones are real."),
    _service("changed-names", 4, "Name", "People and places that got swapped",
             "The wrong witness, accused or authority",
             ["Witness numbers", "Names and places", "Courts and authorities"],
             "When several witnesses share a page, PW4 can become PW1 without anyone noticing. Moolpath checks "
             "who said or did each thing in both versions.",
             None,
             "Evidence credited to the wrong witness can make a case look stronger or weaker than it is, and "
             "you would need the original open beside the English to spot it.",
             "A language model compares the people, places and authorities named in each pair. A finding is "
             "dropped if the names it quotes are not in the documents."),
    _service("legal-force", 5, "Force", "Orders that became optional",
             "A must that turned into a may",
             ["Shall and may", "Duties and permissions", "Conditions and limits"],
             "Courts choose between must and may with care. If the translation swaps them, it changes what the "
             "court ordered.",
             ("अतिरिक्त कारावास भुगतना होगा", "he may undergo additional imprisonment",
              "He shall undergo additional imprisonment."),
             "A mandatory sentence or deadline is enforced differently from an optional one.",
             "A language model compares how strongly each side states a duty, a permission or a condition, and "
             "quotes the words it relied on."),
    _service("legal-meaning", 6, "Meaning", "Words with a different meaning",
             "Terms translated as something else",
             ["Objects and evidence", "Legal terms", "Everyday words"],
             "Some errors are a single ordinary word. A wooden stick becomes an iron rod, and now the weapon "
             "does not fit the medical evidence.",
             ("एक लाठी बरामद की", "recovered an iron rod", "A lathi, a wooden stick, was recovered."),
             "The weapon has to match the medical opinion. In the English it may not, even though the Hindi "
             "record is consistent.",
             "A language model compares what each pair says and explains any difference in one sentence."),
]


def _case(error, slug, title, photo, tags, summary, correct):
    f, (direct, knock) = SAMPLE["findings"][error], reach(error)
    return dict(slug=slug, title=title, photo=photo, tags=tags, summary=summary, correct=correct,
                error=error + 1, hi=f["hi_words"], en=f["en_words"], why=f["why"],
                kind=tags[0], paragraph=f["hi_ids"][0] + 1, direct=direct, knock=knock,
                stats=[(len(direct), "Appeal paragraphs hit directly"),
                       (len(direct) + len(knock), "In doubt in total")],
                reasons=[(x["paragraph"] + 1, x["why"]) for x in SAMPLE["links"]
                         if x["kind"] == "relies" and x["source"] == error])


CASES = [
    _case(0, "the-wrong-date", "The wrong date", "signing", ["Number", "FIR date"],
          "The report was lodged on 15 March. The English says 17 March, and the appeal complains of an "
          "unexplained three-day delay.", "15 March 2019"),
    _case(1, "the-missing-light", "The missing light", "bulb", ["Omission", "Identification"],
          "The witness said a bulb was lit at the scene. The English skips that sentence, and the appeal says "
          "there was no light to see by.", "A bulb was lit"),
    _case(2, "the-known-face", "The known face", "writing", ["Negation", "Identification"],
          "The witness had known the accused since childhood. The English says he did not know him.",
          "Known since childhood"),
    _case(3, "the-iron-rod", "The iron rod", "scales", ["Meaning", "Recovery"],
          "Police recovered a wooden lathi. The English calls it an iron rod, which does not fit the doctor's "
          "opinion.", "A wooden lathi"),
    _case(4, "the-optional-sentence", "The optional term", "gavel", ["Force", "Sentence"],
          "The extra six months for not paying the fine were mandatory. The English makes them optional.",
          "Shall undergo"),
]

_li = lambda url, text: f'<a href="{url}" rel="noopener" target="_blank">{text}</a>'
POSTS = [
    dict(slug="every-word-every-comma", photo="courtroom", title="Why every word and comma counts in an appeal",
         short="What the Supreme Court said in October 2025 about a badly translated trial judgment.",
         sections=[
             ("The case", "In October 2025 the Supreme Court recorded its dissatisfaction with the English translation "
              "of a civil court's judgment. The case was Zoharbee and another v. Imam Khan, heard by Justices Sanjay "
              "Karol and Prashant Kumar Mishra."),
             ("What the Court asked for", "The Court said care is needed so that judges hearing an appeal can "
              "understand what happened in the court below. It pointed to its own order from March 2025, which had "
              "raised the same concern."),
             ("Before the hearing", "An appeal court often has only the translation to work from, so a mistake in it "
              "can go unnoticed. I built Moolpath for the lawyer preparing the appeal, who can still put the original "
              "next to the English and fix it.")],
         quote=("Each word, every comma has an impact on the overall understanding of the matter.",
                "Supreme Court of India, 2025 LiveLaw (SC) 1014"),
         source=_li("https://www.livelaw.in/supreme-court/supreme-court-deplores-poor-english-translation-of-trial-court-judgment-calls-for-greater-care-307267",
                    "LiveLaw, 17 October 2025")),
    dict(slug="horrendous-translations", photo="banner", title="One wrong word stopped a hearing in 2025",
         short="Reinstated became re-establishment, and the judges could not follow the order.",
         sections=[
             ("The word", "In March 2025 a Supreme Court bench was reading a tribunal's order about a teacher's job, "
              "translated from Gujarati. The order meant that the teacher was reinstated. The English said "
              "re-establishment, and the paragraph made no sense."),
             ("The reaction", "According to LiveLaw, the judges called for the president of the Supreme Court "
              "Advocates on Record Association and asked who takes responsibility for translations like this."),
             ("A shortage of translators", "The association's president told the Court that good translators are hard "
              "to find, and that an official translation scheme had been discontinued. Moolpath won't replace a good "
              "translator. It can show a tired reader which lines to look at again.")],
         quote=None,
         source=_li("https://www.livelaw.in/top-stories/supreme-court-flags-horrendous-translations-says-aors-must-act-responsibly-conveys-concerns-to-scaora-president-286786",
                    "LiveLaw, 18 March 2025")),
    dict(slug="how-one-error-spreads", photo="files", title="How one wrong date spreads through an appeal",
         short="A two-day mistake in the sample case, followed from the record to the final ground.",
         sections=[
             ("Paragraph 2 of the record", "In the sample case, which is made up, the police report was lodged on "
              "15 March. The English translation says 17 March."),
             ("Paragraphs 2 and 3 of the appeal", "Paragraph 2 says the prosecution never explained a delay of three "
              "days. Paragraph 3 says the delay gave time to invent a false story, so the report deserves no weight."),
             ("Paragraph 11", "This one asks for the conviction to be set aside because the report carries no weight. "
              "It never mentions the date, but it relies on paragraph 3, which does."),
             ("Fixing it", "If you correct the date in paragraph 2 and stop there, paragraphs 3 and 11 are still "
              "wrong. The app lists all three under the error.")],
         quote=None, source=""),
    dict(slug="how-we-use-irys", photo="binders", title="How Moolpath uses the Irys Blackboard",
         short="Irys's open-source code works out which appeal paragraphs reopen when a translation fails.",
         sections=[
             ("The Blackboard", "Irys publishes Stateful Swarms, an open-source project that keeps track of claims and "
              "evidence. Its Blackboard records claims and the decisions that rest on them. When someone disputes a "
              "claim, it reopens every decision built on that claim."),
             ("In an appeal", "Moolpath records each flagged passage as a claim that the translation is reliable, and "
              "each appeal paragraph as a decision resting on it. A flagged error disputes the claim, so the "
              "Blackboard reopens the paragraphs that depend on it. Reject the error and they close again."),
             ("Whose code is whose", "The reopening logic is Irys's own code, unchanged, and it runs in your browser. "
              "I wrote the parts that match passages, find errors and link them to the appeal. You can download the "
              "full Blackboard log from the app.")],
         quote=None, source=_li("https://github.com/dl1683/irys-stateful-swarms", "Irys Stateful Swarms on GitHub, MIT License")),
    dict(slug="what-our-tests-showed", photo="writing", title="What my own tests did and did not show",
         short="Results on short and long documents, and why there is no accuracy figure on this site.",
         sections=[
             ("The test", "I planted errors in matched Hindi and English legal text. Then I compared the AI checker "
              "with one plain question to the same AI model."),
             ("Short documents", "It was a tie. If you have one short page, pasting both versions into a good chatbot "
              "may work just as well."),
             ("Long documents", "Checking in small batches caught more of the planted errors than one long question "
              "did. It also raised more alarms to go through, and anyone could copy the method."),
             ("Why there is no figure", "The errors were planted, the text came from laws instead of trial records, "
              "and no lawyer has reviewed the results. A percentage from that test would mislead you. I think the "
              "useful part is the link from each error to the appeal.")],
         quote=None, source=""),
    dict(slug="why-no-scans", photo="signing", title="Why Moolpath does not read scanned pages",
         short="A misread letter looks just like a mistranslation, so the app asks for typed text.",
         sections=[
             ("Scanning adds its own mistakes", "Software that turns scans into text gets letters wrong, most of all "
              "on old or faint Hindi pages. One misread digit would be reported as a wrong date in the translation."),
             ("Old fonts", "Some older PDFs look fine on screen but copy out as garbled letters. The app checks for "
              "this and asks for readable Hindi text."),
             ("If you only have a scan", "Type out the passages your appeal depends on and check those first. The app "
              "takes pasted Unicode text or a plain .txt file.")],
         quote=None, source=""),
]
DATE = "1 January 2027"

PROCESS = [("1 - Match", "Pairs each Hindi passage with its English translation"),
           ("2 - Compare", "Looks for errors and quotes both sides"),
           ("3 - Trace", "Lists the appeal paragraphs that rely on each error")]
STEPS = [("01", "Paste the text", "The Hindi original, the English translation and, if you have it, the appeal"),
         ("02", "Match passages", "Code pairs up the two versions and marks any gaps"),
         ("03", "Compare meaning", "An AI model looks for seven kinds of error in each pair"),
         ("04", "Check the quotes", "A finding is dropped if its words are not in your documents"),
         ("05", "Trace the appeal", "The Irys Blackboard reopens each paragraph that relied on an error")]
FAQ = [("What does Moolpath do?", "It compares a Hindi court record with its English translation and flags likely "
        "errors. If you add the appeal, it also shows which paragraphs depend on each one."),
       ("Is this legal advice?", "No. It points to passages worth checking. A person who reads both languages "
        "should confirm every finding."),
       ("What happens to my documents?", dict(
           ai="They go to this server and to the AI model it is set up with, which does the comparison. The result stays in "
              "memory for about an hour and your documents are never written to disk.",
           basic="They go only to this server, and no AI reads them. The result stays in memory for about an hour "
                 "and your documents are never written to disk.",
           sample="This site never receives them, because it only runs the sample case. To check your own, run "
                  "Moolpath on your computer. The basic check stays on your machine. The full check sends the text "
                  "to the AI model you choose, and that can be one running on your own computer.")),
       ("Can it read scanned pages?", "No. Paste typed text or upload a .txt file. A misread scan would look like "
        "a translation error."),
       ("How accurate is it?", "I don't have a figure worth quoting, because I have mostly tested it on errors I "
        "planted myself. It will miss some errors and flag some wording that is fine."),
       ("What does it cost?", dict(
           ai="Nothing. Checks are limited per hour because each one costs me money to run.", basic="Nothing.",
           sample="Moolpath is free. If you turn on the full check with a paid AI service, that service bills you.")),
       ("Which languages work?", "Hindi to English for now.")]
CREDITS = [("Moolpath", "Built by one person for the Irys AI Olympiad", "/about"),
           ("Irys Blackboard", "Decides which appeal paragraphs reopen. MIT License, by Irys", "https://github.com/dl1683/irys-stateful-swarms"),
           ("Claude", "The language model used for the sample case and the tests, by Anthropic", "https://www.anthropic.com/claude"),
           ("ClauseCheck", "The app's layout follows the product screen in this free template", "https://clausecheck.framer.ai/"),
           ("Protexy", "The site's design is based on this template by RedDevs", "https://protexy.framer.website/"),
           ("Anuvaad corpus", "Court sentences used for testing, CC BY 4.0", "https://github.com/project-anuvaad/anuvaad-parallel-corpus"),
           ("MILPaC", "Matched legal text used for testing", "https://github.com/Law-AI/MILPaC"),
           ("Unsplash", "Photographs, under the Unsplash licence", "https://unsplash.com/license"),
           ("Open fonts", "Inter, Inter Tight, Manrope and Noto Sans Devanagari", "https://fonts.google.com/")]

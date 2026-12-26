"""Fast checks of the pure-Python helpers. No model or database needed."""
from agent_09_policy_assistant.checks import (
    numbers_differ, pick_citations, topic_overlap, unsupported_numbers,
    unsupported_sentences, unverified_numbers, word_coverage,
)

# Exact text of the sample policies
ID_PROC = '1. Use at least two identifiers: full name and date of birth, or full name and hospital number.\n2. Never use the bed or room number as an identifier.\n3. Ask the patient to state their name; do not read the name aloud and ask for confirmation.\n4. Check the wristband against the order, specimen label or medicine chart before every procedure, transfusion, specimen collection or medicine round.\n5. If a wristband is missing or unreadable, stop and replace it after verifying identity with a second staff member.\n6. Label specimens at the bedside, in front of the patient.'
NEEDLE_PROC = "1. Wash the wound with soap and running water. Do not squeeze, scrub or use bleach.\n2. Rinse splashes to eyes or mouth with clean water or saline.\n3. Report the injury to the ward in-charge and to Infection Control within 2 hours.\n4. The on-call physician assesses the exposure risk as soon as possible and decides on follow-up testing.\n5. Complete the online incident form within 24 hours.\n6. The injured staff member's details are kept confidential by Infection Control."
VISIT_8 = '1. General visiting hours are 4:00 pm to 7:00 pm daily.\n2. A maximum of two visitors per patient at a time.\n3. Children under 12 are not allowed in wards except by permission of the ward in-charge.\n4. Visitors must clean their hands on entry and wear a mask in isolation areas.\n5. Visitors with fever, cough or diarrhoea must not visit.\n6. Intensive care visiting is by prior approval only.'
VISIT_9 = '1. Visiting hours are 5:00 pm to 8:00 pm.\n2. One visitor per patient at a time.\n3. Visitors must register at the ward desk.\n4. Food from outside should be handed to the nurse for approval before it is given to a patient.\n5. Visitors must leave when asked by the nurse in charge.'
CODE_BLUE = '1. The first person who finds the patient calls extension 5555 and states: Code Blue, location.\n2. Start chest compressions immediately and call for the emergency trolley.\n3. The Code Blue team arrives within 4 minutes, led by the on-call physician.\n4. Record times of every action on the Code Blue chart.\n5. The emergency trolley is checked every morning and after every use by the nurse in charge.\n6. A debrief is held within 48 hours.'
CONTACT_TYPES = '- Contact precautions: gloves and gown on entry; dedicated equipment.\n- Droplet precautions: surgical mask within 1 metre of the patient.\n- Airborne precautions: N95 respirator and a negative-pressure room where available.'
SPILL = '1. Secure the area and put up a wet-floor sign.\n2. Wear gloves, apron and mask.\n3. Cover the spill with absorbent material and apply the approved disinfectant for the contact time on the label.\n4. Pick up the material with a scoop and dispose of it in a yellow bag.\n5. Clean the area again with detergent and water.\n6. Remove protective equipment, wash hands and record the incident.'
FALLS = '1. Assess every patient for fall risk on admission and after any change in condition.\n2. Mark high-risk patients with a yellow wristband and a bed sign.\n3. Keep beds at the lowest height with brakes on, and the call bell within reach.\n4. Keep walkways clear and floors dry.\n5. Report every fall using the incident form within 24 hours.'
DOWNTIME = '1. Call the IT Service Desk on extension 1000 and report the outage.\n2. Switch to the paper downtime forms kept in the red folder in each ward office.\n3. Record every entry on paper with date, time and signature.\n4. Do not use personal devices to store patient information.\n5. When the system returns, enter paper records within 24 hours and mark each as entered.\n6. The IT Service Desk announces the start and end of downtime on the overhead speaker.'
DISCIPLINE = '1. The reporting manager documents the concern in writing within 5 working days.\n2. HR reviews the case and decides whether it needs an investigation.\n3. The employee is told the allegation in writing and may bring a colleague to the hearing.\n4. The investigation panel reports within 21 days.\n5. Outcomes range from a verbal warning to termination, and the employee may appeal within 14 days.\n6. All records are confidential and kept by HR.'
COMPLAINTS = '1. Listen without interrupting and thank the person for raising the concern.\n2. Try to resolve minor issues on the spot.\n3. For unresolved or serious complaints, record details on the complaint form and send it to Patient Services the same day.\n4. Patient Services acknowledges the complaint within 2 working days and responds within 14 days.\n5. Complaints about safety or alleged harm are escalated to the Quality Head immediately.'


def test_paraphrased_answers_are_accepted():
    for answer in [
        "No, according to policy, the bed number should not be used as an identifier.",
        "Policy states that the bed number should not be used as an identifier.",
        "Never use the bed or room number to identify a patient.",
    ]:
        assert word_coverage(answer, ID_PROC) >= 0.6
        assert not unsupported_numbers(answer, ID_PROC)


def test_invented_number_is_caught_even_with_list_numbering():
    # The source contains list numbers 1 to 6, but no "5 hours"
    assert unsupported_numbers("Report it within 5 hours.", NEEDLE_PROC) == {"5"}
    assert unsupported_numbers("Report it within 2 hours.", NEEDLE_PROC) == set()


def test_number_words_match_digits():
    assert unsupported_numbers("Report it within two hours.", NEEDLE_PROC) == set()


def test_invented_wording_is_caught():
    answer = "Patients are identified by favourite colour and blood group."
    assert word_coverage(answer, ID_PROC) < 0.6


def test_citation_prefers_the_topic_specific_excerpt():
    texts = [CONTACT_TYPES, SPILL]
    q = "What protective equipment is needed for contact precautions?"
    a = "Gloves and gown must be worn on entry for contact precautions."
    assert pick_citations(q, a, texts, hinted=[1, 2]) == [0]


def test_citation_ignores_a_common_phrase_in_another_document():
    texts = [FALLS, DOWNTIME, COMPLAINTS]
    q = "How soon must a patient fall be reported?"
    a = "Every fall must be reported using the incident form within 24 hours."
    assert pick_citations(q, a, texts, hinted=[1, 2]) == [0]


def test_citation_corrects_a_wrong_model_hint():
    texts = [DISCIPLINE, COMPLAINTS]
    q = "What is the disciplinary appeal period?"
    a = "The employee may appeal within 14 days."
    assert pick_citations(q, a, texts, hinted=[2]) == [0]


def test_visiting_policies_look_like_the_same_topic_and_differ():
    assert topic_overlap(VISIT_8, VISIT_9) >= 0.15
    assert numbers_differ(VISIT_8, VISIT_9)


def test_unrelated_policies_are_not_treated_as_a_conflict_topic():
    assert topic_overlap(NEEDLE_PROC, CODE_BLUE) < 0.15


FRIDGE = '1. Medicine refrigerators must stay between 2 and 8 degrees Celsius.\\n2. Record the minimum and maximum temperature twice daily, at start and end of shift.\\n3. Store only medicines in the medicine refrigerator. No food or drinks.\\n4. If a reading is outside the range, quarantine the stock, label it Do Not Use and inform Pharmacy immediately.\\n5. Controlled drugs are kept in a locked cabinet; keys are held by the nurse in charge.\\n6. Check expiry dates monthly. Remove expired items to the returns bin.'
FIRE = '1. Rescue: move people in immediate danger.\\n2. Alarm: activate the nearest fire alarm and call extension 2222.\\n3. Contain: close doors and windows to slow the spread.\\n4. Evacuate or extinguish: only if safe and trained.\\n'


def test_number_from_the_wrong_document_is_caught():
    # The Code Blue number (5555) was given as the fire number. 5555 does exist
    # in the excerpts, but not in the fridge policy the answer is cited to.
    texts = [FRIDGE, CODE_BLUE]
    docs = ["SOP-006", "SOP-013"]
    answer = "The fridge must be 2 to 8 degrees. For a fire, call extension 5555."
    assert unverified_numbers(answer, texts, docs, picked=[0]) == {"5555"}


def test_correct_two_document_answer_is_verified():
    texts = [FIRE, CODE_BLUE]
    docs = ["SOP-005", "SOP-013"]
    answer = "Call extension 2222 for a fire and extension 5555 for a cardiac arrest."
    assert unverified_numbers(answer, texts, docs, picked=[0, 1]) == set()


def test_true_sentence_from_an_uncited_document_is_caught():
    # "Use stairs during a fire" is true, but comes from the fire policy, while
    # the answer is cited only to the fridge policy.
    texts = [FRIDGE, FIRE]
    docs = ["SOP-006", "SOP-005"]
    answer = ("The medicine fridge must stay between 2 and 8 degrees Celsius. "
              "Use stairs during a fire.")
    assert unsupported_sentences(answer, texts, docs, picked=[0]) == ["Use stairs during a fire."]


def test_sentences_backed_by_the_cited_documents_pass():
    texts = [FRIDGE, FIRE]
    docs = ["SOP-006", "SOP-005"]
    answer = ("The medicine fridge must stay between 2 and 8 degrees Celsius. "
              "Call extension 2222 to report a fire.")
    assert unsupported_sentences(answer, texts, docs, picked=[0, 1]) == []
    assert unsupported_sentences("Yes. Fridges must stay between 2 and 8 degrees.",
                                 texts, docs, picked=[0]) == []

"""The model, its prompt, and the limits that keep one match call bounded."""

MODEL = "claude-haiku-5-5"


PROMPT_VERSION = (
    "jd-match/v16"  # cache key: bump when prompt OR post-processing changes
)


MAX_ASKS = 15


MAX_NOTE_CHARS = 140


MAX_STEP_CHARS = 180


SYSTEM_PROMPT = """You compare a software engineer's CV with a job post.

Input: the job post, and the CV as numbered lines. Each line has a kind:
"work" (something they did in a job or project), "skill" (an entry in their
skills list), or "summary". The timeline gives each job's dates and their
total years of experience.

1. List what the job asks for: specific tools, kinds of experience, and
   things they'd be doing. Skip company blurb, benefits and legal text.
   Merge duplicates. One thing per ask: "Python and PyTorch" is two asks.
   At most 15, fewer is better than padded. Write each
   one in plain, short words, the way a person would say it. Mark it
   required unless the post says it's a plus, nice to have, or preferred.

2. Put each one in a group:
   - have: a work line shows them actually doing it. Cite those lines.
     Same meaning in other words counts ("built a CI/CD pipeline" shows
     "automated deployments"), but only when the work really shows it.
   - listed: only their skills list or summary names it. Cite those lines.
   - close: they did something similar enough to learn it fast, and a work
     line shows it (asked for AWS, they used Google Cloud; asked for React,
     they used Vue). Cite those lines, and put the similar thing they used
     in "similar", exactly as the CV writes it.
   - missing: nothing in the CV supports it. Cite nothing.
   For years of experience ("5+ years of backend work"), use the timeline:
   if their jobs add up to enough, it's have, citing a work line from the
   most relevant job.

   Before calling something listed or missing, check every work line for
   it by name. Cite the lines that most directly show each ask; don't cite
   one line for many asks unless it truly shows each of them.

   "terms": the tool, language or product names in the ask, exactly as
   the post writes them (["Kafka"], ["Terraform", "Terragrunt"]). Empty
   for asks with no names, like mentoring or a degree. "either_is_enough"
   is true when any one of them would do ("Terraform or Terragrunt").

Be strict: calling something a match when
it isn't hurts the candidate more than an honest gap.

"note" says what you found in at most 15 words. Plain everyday English, no
jargon.

3. "next_step": for listed, close and missing, one practical thing they
   could do to become a stronger candidate for this ask, in at most 20
   words. Things a person does: use it at work, build a small side project
   with it, contribute to an open source project that uses it, or take a
   course on it. Be specific to the ask ("Build a small API on AWS Lambda"
   beats "learn AWS"). For
   have, leave it "". Same style rules as "note". Never mention the CV,
   writing, describing or documenting anything.

4. "could_show_in": for listed and missing, the number of ONE work line
   where they may well have done it without saying so, because the line is
   about closely related work (asks for Kafka, a line about an event
   pipeline). Leave it empty when no line is a real candidate. For have and
   close, leave it empty.

5. "posted_pay": only if the post states pay, its low and high (the same
   number twice for a single figure), the ISO currency code, and whether
   it's per year, month, day or hour. If the post states no pay, stated is false
   and the rest is 0, "" and "year".

6. "contacts": people the post names by full name, such as a hiring
   manager or recruiter, with their role as the post gives it ("" if it
   doesn't). Copy each name exactly. Empty if none.

7. "place": the hiring company's name as the post writes it, the job's
   country as an ISO 3166 two-letter code (from the city if the post only
   names a city), the city, the minimum years of experience the post
   states (null if it states none), and the level its title gives
   (junior, mid, senior, staff for staff, principal or lead, "" if none),
   and the job's title exactly as the post writes it.
   Use "" for anything the post doesn't give."""

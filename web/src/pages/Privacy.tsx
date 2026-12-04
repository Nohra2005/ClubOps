import { Link } from 'react-router';

/** Contact for privacy questions and deletion requests; Google requires one. */
export const PRIVACY_CONTACT = 'clubops.agent@gmail.com';

/** Public route: reachable without signing in, as Google's consent screen requires. */
export default function Privacy() {
  return (
    <main className="legal-page">
      <p>
        <Link to="/login">← Back to sign in</Link>
      </p>
      <h1>ClubOps privacy policy</h1>
      <p>Last updated: 4 December 2026</p>
      <p>
        ClubOps is a university course project (EECE 503N/798S, American University of Beirut). It
        helps student club cabinets plan events, keep track of approvals and tasks, and remember
        what previous cabinets learned. This page explains what it does with your data.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li>
          <strong>Google sign-in:</strong> your name and e-mail address, only to check that you are
          on your club's cabinet list.
        </li>
        <li>
          <strong>Google Calendar:</strong> if you connect it, ClubOps creates and updates event and
          reminder entries on your club's calendar and shares that calendar with cabinet members. It
          reads only what it needs to keep those entries correct.
        </li>
        <li>
          <strong>Gmail (optional):</strong> only if a cabinet member connects it, with read-only
          access.
        </li>
        <li>
          <strong>What you type or upload:</strong> event descriptions, answers to setup questions,
          chat messages and club documents.
        </li>
        <li>
          <strong>Usage records:</strong> counts, timings and costs of AI requests, without the text
          of the requests.
        </li>
      </ul>

      <h2>How we use it</h2>
      <p>
        Only to run ClubOps for your club: checking who may sign in, planning events, creating
        calendar entries, and answering questions from your club's own records. We do not sell your
        data, show advertising, or use it to build profiles.
      </p>

      <h2>Optional OSA form filler</h2>
      <p>
        The Chrome extension reads a selected event’s latest saved proposal through your signed-in
        ClubOps tab only when you click Fill. It places supported answers in the OSA Microsoft Form
        for your review. It does not submit the form, upload files, collect your AUB password or
        copy your ClubOps login credentials. Student ID and phone fields stay manual. Proposal
        answers are not saved in extension storage or sent to an AI service. A temporary
        browser-session report keeps the event title, revision and field completion status so you
        can reopen it; that report is removed when its form tab closes or the browser session ends.
        Once answers are placed in Microsoft Forms, Microsoft’s and AUB’s handling of form data
        applies.
      </p>

      <h2>AI processing</h2>
      <p>
        To draft plans and answers, ClubOps sends text to an AI model through OpenRouter. Before
        sending, AUB ID numbers are replaced with a placeholder. Names, e-mail addresses, phone
        numbers and web links are kept, because who to contact and where to go are the club's
        know-how, so please do not type information you would not want the model to see.
      </p>

      <h2>Where it is stored and who can see it</h2>
      <p>
        Data is stored on a server hosted on Microsoft Azure. Each club's records are kept separate:
        members of one club cannot open another club's data. Google calendar access tokens are
        stored encrypted. Only your club's cabinet members, and the project team for maintenance,
        can access your club's data.
      </p>

      <h2>Google user data</h2>
      <p>
        ClubOps's use and transfer to any other app of information received from Google APIs will
        adhere to the{' '}
        <a
          href="https://developers.google.com/terms/api-services-user-data-policy"
          target="_blank"
          rel="noopener noreferrer"
        >
          Google API Services User Data Policy
        </a>
        , including the Limited Use requirements. Data from Google is used only to provide the
        features described above and is not used to train AI models.
      </p>

      <h2>Keeping and deleting data</h2>
      <p>
        Data is kept while your club uses ClubOps. There is no automatic deletion yet. To have your
        data deleted, or to disconnect Google, e-mail us at the address below. You can also remove
        ClubOps's access at any time in your Google Account under Security, Third-party access.
      </p>

      <h2>Contact</h2>
      <p>
        Questions or deletion requests: <a href={`mailto:${PRIVACY_CONTACT}`}>{PRIVACY_CONTACT}</a>
      </p>
    </main>
  );
}

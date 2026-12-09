import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

export default function Help() {
  const { settings } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("help");

  useEffect(() => {
    api
      .get("/help")
      .then((result) => setData(result.data))
      .catch((err) => setError(err.message));
  }, []);

  if (error) return <div className="alert alert-danger">{error}</div>;
  if (!data) return <div className="panel">Loading help...</div>;

  const contacts = data.contacts || {};

  return (
    <>
      <PageHeader
        title="Help & policies"
        subtitle={`${contacts.company_name || settings.company_name || "HR"} support, user policy, and security policy.`}
      />
      <div className="help-tabs">
        {[
          ["help", "Help"],
          ["user_policy", "User policy"],
          ["security_policy", "Security policy"],
          ["contacts", "HR & IT contacts"],
        ].map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`btn ${tab === id ? "btn-primary" : "btn-light"}`}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "help" && (
        <section className="panel">
          <h2 className="h5">Common questions</h2>
          <div className="help-faq">
            {(data.faq || []).map((item) => (
              <article key={item.q} className="help-faq-item">
                <strong>{item.q}</strong>
                <p>{item.a}</p>
              </article>
            ))}
          </div>
          <p className="mb-0">
            You can also open <Link to="/profile">My profile</Link> for your details, or <Link to="/notifications">Notifications</Link> for alert preferences.
          </p>
        </section>
      )}

      {tab === "user_policy" && (
        <PolicyPanel policy={data.user_policy} />
      )}

      {tab === "security_policy" && (
        <PolicyPanel policy={data.security_policy} />
      )}

      {tab === "contacts" && (
        <section className="panel">
          <h2 className="h5">Who to contact</h2>
          <div className="help-contacts">
            <article>
              <h3 className="h6">HR</h3>
              <p className="mb-1"><strong>Email:</strong> {contacts.hr_email || "Not set"}</p>
              <p className="mb-0"><strong>Phone:</strong> {contacts.hr_phone || "Not set"}</p>
            </article>
            <article>
              <h3 className="h6">IT</h3>
              <p className="mb-1"><strong>Email:</strong> {contacts.it_email || "Not set"}</p>
              <p className="mb-0"><strong>Phone:</strong> {contacts.it_phone || "Not set"}</p>
            </article>
          </div>
          <p className="form-text mt-3 mb-0">Support hours: {contacts.support_hours || "Not set"}</p>
          <p className="form-text">Super Admin can edit these contacts in Settings.</p>
        </section>
      )}
    </>
  );
}

function PolicyPanel({ policy }) {
  if (!policy) return null;
  return (
    <section className="panel">
      <h2 className="h5">{policy.title}</h2>
      {(policy.sections || []).map((section) => (
        <article key={section.heading} className="help-policy-section">
          <h3 className="h6">{section.heading}</h3>
          <p>{section.body}</p>
        </article>
      ))}
    </section>
  );
}

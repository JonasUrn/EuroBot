// Creates the append-only audit-log role, user and indexes.
//
// Run ONCE per cluster, connected as a user with userAdmin/dbAdmin rights:
//
//   mongosh "<admin connection string>" \
//     --eval 'var AUDIT_PASSWORD="<generated password>"' \
//     api/scripts/atlas-audit-role.js
//
// On Atlas you can run this from mongosh against the cluster; the role and user
// are cluster-scoped and appear in the Atlas UI under Database Access.
//
// See docs/ops/audit-log-mongo-roles.md for what this buys and why.

const AUDIT_DB = "cs_support_bot_audit";
const AUDIT_COLLECTION = "audit_log";

if (typeof AUDIT_PASSWORD === "undefined" || !AUDIT_PASSWORD) {
  throw new Error(
    "Pass the password: mongosh ... --eval 'var AUDIT_PASSWORD=\"...\"' this-file.js"
  );
}

const auditDb = db.getSiblingDB(AUDIT_DB);

// The indexes must exist before the scoped user is created, because that user
// cannot create them: createIndex is not one of its two granted actions.
auditDb[AUDIT_COLLECTION].createIndex(
  { chain_id: 1, seq: 1 },
  { name: "audit_chain_seq_unique", unique: true }
);
auditDb[AUDIT_COLLECTION].createIndex(
  { enterprise_id: 1, timestamp: -1 },
  { name: "audit_enterprise_time" }
);
auditDb[AUDIT_COLLECTION].createIndex(
  { actor_id: 1, timestamp: -1 },
  { name: "audit_actor_time" }
);

// Exactly two actions on exactly one collection. No update, no remove, no drop,
// no collMod. This is what makes the log append-only against application code.
auditDb.createRole({
  role: "auditAppendOnly",
  privileges: [
    {
      resource: { db: AUDIT_DB, collection: AUDIT_COLLECTION },
      actions: ["find", "insert"],
    },
  ],
  roles: [],
});

auditDb.createUser({
  user: "eurobot_audit",
  pwd: AUDIT_PASSWORD,
  roles: [{ role: "auditAppendOnly", db: AUDIT_DB }],
});

print("Created role auditAppendOnly and user eurobot_audit on " + AUDIT_DB);
print(
  "Set MONGODB_AUDIT_URI to a connection string for eurobot_audit, and make " +
    "sure the main application user has NO role on " +
    AUDIT_DB +
    "."
);

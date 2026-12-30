PRAGMA foreign_keys = ON;
CREATE TABLE organizations (
  id TEXT NOT NULL,
  name TEXT NOT NULL,
  PRIMARY KEY (id)
);
CREATE TABLE users (
  id TEXT NOT NULL,
  subject TEXT NOT NULL,
  PRIMARY KEY (id)
);
CREATE TABLE workspaces (
  id TEXT NOT NULL,
  organization TEXT NOT NULL,
  locale TEXT NOT NULL,
  PRIMARY KEY (id),
  FOREIGN KEY (organization) REFERENCES organizations (id)
);
CREATE TABLE memberships (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  user TEXT NOT NULL,
  role TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (user) REFERENCES users (id),
  UNIQUE (workspace,user), CHECK(role IN ('owner','editor','viewer'))
);
CREATE TABLE brands (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  name TEXT NOT NULL,
  domain TEXT,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id)
);
CREATE TABLE products (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  brand TEXT NOT NULL,
  name TEXT NOT NULL,
  approved_claims TEXT,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, brand) REFERENCES brands (workspace, id)
);
CREATE TABLE competitors (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  brand TEXT NOT NULL,
  rival TEXT NOT NULL,
  valid_from DATE NOT NULL,
  valid_until DATE,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, brand) REFERENCES brands (workspace, id),
  FOREIGN KEY (workspace, rival) REFERENCES brands (workspace, id),
  CHECK(brand<>rival)
);
CREATE TABLE creators (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  display_name TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id)
);
CREATE TABLE accounts (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  platform TEXT NOT NULL,
  external_id TEXT NOT NULL,
  creator TEXT,
  brand TEXT,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, creator) REFERENCES creators (workspace, id),
  FOREIGN KEY (workspace, brand) REFERENCES brands (workspace, id),
  UNIQUE (workspace,platform,external_id)
);
CREATE TABLE campaigns (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  product TEXT NOT NULL,
  title TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, product) REFERENCES products (workspace, id)
);
CREATE TABLE posts (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  account TEXT NOT NULL,
  external_id TEXT NOT NULL,
  published_at TIMESTAMP NOT NULL,
  kind TEXT NOT NULL,
  permalink TEXT,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, account) REFERENCES accounts (workspace, id),
  UNIQUE (workspace,account,external_id)
);
CREATE TABLE assets (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  digest TEXT NOT NULL,
  object_key TEXT NOT NULL,
  mime TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  UNIQUE(workspace,digest)
);
CREATE TABLE post_assets (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  post TEXT NOT NULL,
  asset TEXT NOT NULL,
  ordinal INTEGER NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, post) REFERENCES posts (workspace, id),
  FOREIGN KEY (workspace, asset) REFERENCES assets (workspace, id),
  UNIQUE(workspace,post,ordinal)
);
CREATE TABLE videos (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  asset TEXT NOT NULL,
  duration_ms INTEGER NOT NULL,
  fps REAL NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, asset) REFERENCES assets (workspace, id)
);
CREATE TABLE images (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  asset TEXT NOT NULL,
  width INTEGER NOT NULL,
  height INTEGER NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, asset) REFERENCES assets (workspace, id)
);
CREATE TABLE advertisements (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  campaign TEXT,
  post TEXT NOT NULL,
  brand TEXT NOT NULL,
  external_id TEXT NOT NULL,
  network TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, campaign) REFERENCES campaigns (workspace, id),
  FOREIGN KEY (workspace, post) REFERENCES posts (workspace, id),
  FOREIGN KEY (workspace, brand) REFERENCES brands (workspace, id),
  UNIQUE(workspace,network,external_id),
  UNIQUE(workspace,id,post)
);
CREATE TABLE observations (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  post TEXT NOT NULL,
  ad TEXT,
  source TEXT NOT NULL,
  observed_at TIMESTAMP NOT NULL,
  status TEXT NOT NULL,
  captured_at TIMESTAMP NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, post) REFERENCES posts (workspace, id),
  FOREIGN KEY (workspace, ad) REFERENCES advertisements (workspace, id),
  UNIQUE(workspace,post,ad,source,observed_at),
  FOREIGN KEY(workspace,ad,post) REFERENCES advertisements(workspace,id,post)
);
CREATE TABLE snapshots (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  observation TEXT NOT NULL,
  metric TEXT NOT NULL,
  unit TEXT NOT NULL,
  value INTEGER,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, observation) REFERENCES observations (workspace, id),
  UNIQUE(workspace,observation,metric), CHECK(value>=0)
);
CREATE TABLE comments (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  post TEXT NOT NULL,
  external_id TEXT NOT NULL,
  body TEXT NOT NULL,
  locale TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, post) REFERENCES posts (workspace, id)
);
CREATE TABLE reviews (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  product TEXT NOT NULL,
  body TEXT NOT NULL,
  locale TEXT NOT NULL,
  observed_at TIMESTAMP NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, product) REFERENCES products (workspace, id)
);
CREATE TABLE hooks (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  post TEXT NOT NULL,
  body TEXT NOT NULL,
  end_ms INTEGER NOT NULL,
  method TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, post) REFERENCES posts (workspace, id)
);
CREATE TABLE formats (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  name TEXT NOT NULL,
  version TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id)
);
CREATE TABLE categories (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  name TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id)
);
CREATE TABLE topics (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  category TEXT NOT NULL,
  label TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, category) REFERENCES categories (workspace, id)
);
CREATE TABLE annotations (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  post TEXT NOT NULL,
  topic TEXT NOT NULL,
  format_id TEXT NOT NULL,
  model TEXT NOT NULL,
  confidence REAL NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, post) REFERENCES posts (workspace, id),
  FOREIGN KEY (workspace, topic) REFERENCES topics (workspace, id),
  FOREIGN KEY (workspace, format_id) REFERENCES formats (workspace, id),
  CHECK(confidence BETWEEN 0 AND 1)
);
CREATE TABLE trends (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  topic TEXT NOT NULL,
  starts DATE NOT NULL,
  ends DATE NOT NULL,
  score REAL NOT NULL,
  model TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, topic) REFERENCES topics (workspace, id),
  CHECK(ends>starts)
);
CREATE TABLE transcripts (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  video TEXT NOT NULL,
  start_ms INTEGER NOT NULL,
  end_ms INTEGER NOT NULL,
  body TEXT NOT NULL,
  locale TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, video) REFERENCES videos (workspace, id),
  CHECK(end_ms>start_ms AND start_ms>=0)
);
CREATE TABLE storyboards (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  video TEXT NOT NULL,
  start_ms INTEGER NOT NULL,
  end_ms INTEGER NOT NULL,
  image TEXT,
  ocr TEXT,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, video) REFERENCES videos (workspace, id),
  FOREIGN KEY (workspace, image) REFERENCES images (workspace, id),
  CHECK(end_ms>start_ms AND start_ms>=0)
);
CREATE TABLE watchlists (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  brand TEXT NOT NULL,
  cadence_hours INTEGER NOT NULL,
  next_at TIMESTAMP NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, brand) REFERENCES brands (workspace, id),
  CHECK(cadence_hours>0),
  UNIQUE(workspace,brand)
);
CREATE TABLE reports (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  cutoff TIMESTAMP NOT NULL,
  generated_at TIMESTAMP NOT NULL,
  version TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id)
);
CREATE TABLE recommendations (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  report TEXT NOT NULL,
  product TEXT NOT NULL,
  action TEXT NOT NULL,
  rationale TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, report) REFERENCES reports (workspace, id),
  FOREIGN KEY (workspace, product) REFERENCES products (workspace, id)
);
CREATE TABLE memories (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  brand TEXT NOT NULL,
  key_name TEXT NOT NULL,
  value TEXT NOT NULL,
  expires_at TIMESTAMP,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, brand) REFERENCES brands (workspace, id),
  UNIQUE(workspace,brand,key_name)
);
CREATE TABLE evidence (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  locator TEXT NOT NULL,
  rights TEXT NOT NULL,
  digest TEXT NOT NULL,
  captured_at TIMESTAMP NOT NULL,
  expires_at TIMESTAMP,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id)
);
CREATE TABLE support (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  recommendation TEXT NOT NULL,
  evidence_id TEXT NOT NULL,
  role TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, recommendation) REFERENCES recommendations (workspace, id),
  FOREIGN KEY (workspace, evidence_id) REFERENCES evidence (workspace, id)
);
CREATE TABLE sources (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  observation TEXT NOT NULL,
  evidence_id TEXT NOT NULL,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, observation) REFERENCES observations (workspace, id),
  FOREIGN KEY (workspace, evidence_id) REFERENCES evidence (workspace, id)
);
CREATE TABLE feedback_sources (
  id TEXT NOT NULL,
  workspace TEXT NOT NULL,
  evidence_id TEXT NOT NULL,
  comment_id TEXT,
  review_id TEXT,
  PRIMARY KEY (workspace, id),
  FOREIGN KEY (workspace) REFERENCES workspaces (id),
  FOREIGN KEY (workspace, evidence_id) REFERENCES evidence (workspace, id),
  FOREIGN KEY (workspace, comment_id) REFERENCES comments (workspace, id),
  FOREIGN KEY (workspace, review_id) REFERENCES reviews (workspace, id),
  CHECK((comment_id IS NULL) <> (review_id IS NULL))
);
CREATE INDEX ix_workspaces_organization ON workspaces (organization);
CREATE INDEX ix_memberships_user ON memberships (workspace,user);
CREATE INDEX ix_products_brand ON products (workspace,brand);
CREATE INDEX ix_competitors_brand ON competitors (workspace,brand);
CREATE INDEX ix_competitors_rival ON competitors (workspace,rival);
CREATE INDEX ix_accounts_creator ON accounts (workspace,creator);
CREATE INDEX ix_accounts_brand ON accounts (workspace,brand);
CREATE INDEX ix_campaigns_product ON campaigns (workspace,product);
CREATE INDEX ix_posts_account ON posts (workspace,account);
CREATE INDEX ix_post_assets_post ON post_assets (workspace,post);
CREATE INDEX ix_post_assets_asset ON post_assets (workspace,asset);
CREATE INDEX ix_videos_asset ON videos (workspace,asset);
CREATE INDEX ix_images_asset ON images (workspace,asset);
CREATE INDEX ix_advertisements_campaign ON advertisements (workspace,campaign);
CREATE INDEX ix_advertisements_post ON advertisements (workspace,post);
CREATE INDEX ix_advertisements_brand ON advertisements (workspace,brand);
CREATE INDEX ix_observations_post ON observations (workspace,post);
CREATE INDEX ix_observations_ad ON observations (workspace,ad);
CREATE INDEX ix_snapshots_observation ON snapshots (workspace,observation);
CREATE INDEX ix_comments_post ON comments (workspace,post);
CREATE INDEX ix_reviews_product ON reviews (workspace,product);
CREATE INDEX ix_hooks_post ON hooks (workspace,post);
CREATE INDEX ix_topics_category ON topics (workspace,category);
CREATE INDEX ix_annotations_post ON annotations (workspace,post);
CREATE INDEX ix_annotations_topic ON annotations (workspace,topic);
CREATE INDEX ix_annotations_format_id ON annotations (workspace,format_id);
CREATE INDEX ix_trends_topic ON trends (workspace,topic);
CREATE INDEX ix_transcripts_video ON transcripts (workspace,video);
CREATE INDEX ix_storyboards_video ON storyboards (workspace,video);
CREATE INDEX ix_storyboards_image ON storyboards (workspace,image);
CREATE INDEX ix_watchlists_brand ON watchlists (workspace,brand);
CREATE INDEX ix_recommendations_report ON recommendations (workspace,report);
CREATE INDEX ix_recommendations_product ON recommendations (workspace,product);
CREATE INDEX ix_memories_brand ON memories (workspace,brand);
CREATE INDEX ix_support_recommendation ON support (workspace,recommendation);
CREATE INDEX ix_support_evidence_id ON support (workspace,evidence_id);
CREATE INDEX ix_sources_observation ON sources (workspace,observation);
CREATE INDEX ix_sources_evidence_id ON sources (workspace,evidence_id);
CREATE INDEX ix_feedback_sources_evidence_id ON feedback_sources (workspace,evidence_id);
CREATE INDEX ix_feedback_sources_comment_id ON feedback_sources (workspace,comment_id);
CREATE INDEX ix_feedback_sources_review_id ON feedback_sources (workspace,review_id);
CREATE INDEX ix_timeline ON observations(workspace,post,observed_at DESC);
CREATE UNIQUE INDEX ix_organic ON observations(workspace,post,source,observed_at) WHERE ad IS NULL;
CREATE INDEX ix_due ON watchlists(next_at,workspace);
CREATE INDEX ix_expiry ON evidence(expires_at);
CREATE INDEX ix_feed ON posts(workspace,account,published_at DESC);
CREATE TABLE users (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  username      varchar NOT NULL,
  username_key  varchar NOT NULL,
  email         varchar NOT NULL,
  email_key     varchar NOT NULL,
  password_hash varchar NOT NULL,
  bio           varchar,
  image         varchar,
  CONSTRAINT users_username UNIQUE (username_key),
  CONSTRAINT users_email    UNIQUE (email_key)
);

CREATE TABLE follows (
  follower_id bigint NOT NULL REFERENCES users,
  followed_id bigint NOT NULL REFERENCES users,
  PRIMARY KEY (follower_id, followed_id)
);

CREATE TABLE articles (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug        varchar   NOT NULL UNIQUE,
  title       varchar   NOT NULL,
  description varchar   NOT NULL,
  body        varchar   NOT NULL,
  author_id   bigint    NOT NULL REFERENCES users,
  created_at  bigint    NOT NULL,
  updated_at  bigint    NOT NULL
);

CREATE TABLE article_tags (
  article_id bigint  NOT NULL REFERENCES articles ON DELETE CASCADE,
  position   integer NOT NULL,
  tag        varchar NOT NULL,
  PRIMARY KEY (article_id, tag)
);
CREATE INDEX article_tags_tag ON article_tags (tag);

CREATE TABLE favorites (
  article_id bigint NOT NULL REFERENCES articles ON DELETE CASCADE,
  user_id    bigint NOT NULL REFERENCES users,
  PRIMARY KEY (article_id, user_id)
);

CREATE TABLE comments (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  article_id bigint  NOT NULL REFERENCES articles ON DELETE CASCADE,
  author_id  bigint  NOT NULL REFERENCES users,
  body       varchar NOT NULL,
  created_at bigint  NOT NULL
);
CREATE INDEX comments_article ON comments (article_id);

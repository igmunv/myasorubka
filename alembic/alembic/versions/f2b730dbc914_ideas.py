from alembic import op

revision = "f2b730dbc914"
down_revision = "e793f94bc1f2"

def upgrade():
    op.execute("""
CREATE TABLE exchange_ideas (
	id SERIAL NOT NULL, 
	author BIGINT NOT NULL, 
	title VARCHAR(100) NOT NULL, 
	body VARCHAR(2000) NOT NULL, 
	token VARCHAR(32) NOT NULL, 
	created TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	status TEXT DEFAULT 'wait' NOT NULL, 
	selected INTEGER, 
	PRIMARY KEY (id), 
	CHECK (status IN ('wait','open','fail','closed')), 
	FOREIGN KEY(author) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token), 
	FOREIGN KEY(selected) REFERENCES projects (id) ON DELETE SET NULL
)

""")
    op.execute("""CREATE INDEX ix_exchange_status ON exchange_ideas (status, id)""")
    op.execute("""CREATE INDEX ix_exchange_author ON exchange_ideas (author, id)""")
    op.execute("""
CREATE TABLE exchange_posts (
	id SERIAL NOT NULL, 
	idea INTEGER NOT NULL, 
	author BIGINT NOT NULL, 
	kind TEXT NOT NULL, 
	body VARCHAR(1000) NOT NULL, 
	token VARCHAR(32) NOT NULL, 
	status TEXT DEFAULT 'wait' NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (kind IN ('note','link')), 
	CHECK (status IN ('wait','open','fail')), 
	FOREIGN KEY(idea) REFERENCES exchange_ideas (id) ON DELETE CASCADE, 
	FOREIGN KEY(author) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token)
)

""")
    op.execute("""CREATE INDEX ix_exchange_posts ON exchange_posts (idea, kind, status, id)""")
    op.execute("""
CREATE TABLE exchange_projects (
	project INTEGER NOT NULL, 
	idea INTEGER NOT NULL, 
	PRIMARY KEY (project), 
	FOREIGN KEY(project) REFERENCES projects (id) ON DELETE CASCADE, 
	FOREIGN KEY(idea) REFERENCES exchange_ideas (id) ON DELETE CASCADE
)

""")
    op.execute("""CREATE INDEX ix_exchange_projects_idea ON exchange_projects (idea)""")
    op.execute("""
CREATE TABLE exchange_votes (
	idea INTEGER NOT NULL, 
	voter BIGINT NOT NULL, 
	value INTEGER NOT NULL CHECK (value IN (-1,1)), 
	PRIMARY KEY (idea, voter), 
	FOREIGN KEY(idea) REFERENCES exchange_ideas (id) ON DELETE CASCADE, 
	FOREIGN KEY(voter) REFERENCES users (id) ON DELETE CASCADE
)

""")
    op.execute("""
CREATE TABLE exchange_work (
	idea INTEGER NOT NULL, 
	developer BIGINT NOT NULL, 
	PRIMARY KEY (idea, developer), 
	FOREIGN KEY(idea) REFERENCES exchange_ideas (id) ON DELETE CASCADE, 
	FOREIGN KEY(developer) REFERENCES users (id) ON DELETE CASCADE
)

""")

def downgrade():
    op.drop_table("exchange_work")
    op.drop_table("exchange_votes")
    op.drop_table("exchange_projects")
    op.drop_table("exchange_posts")
    op.drop_table("exchange_ideas")

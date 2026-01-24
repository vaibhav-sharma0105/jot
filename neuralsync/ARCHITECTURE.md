graph TD
    User((User))

    subgraph UI [Streamlit Frontend]
        Main[main.py]
        AC[Action Center]
        PH[Project Hub]
        IP[Ingest & Process]
        Settings[Settings]
    end

    subgraph Logic [Application Logic]
        DB_Layer[src/database.py]
        AI_Layer[src/ai_engine.py]
        Email_Layer[src/email_ingest.py]
    end

    subgraph Persistence [Data Storage]
        SQLite[(neural_sync.db)]
        Config[user_config.json]
    end

    subgraph External [External Services]
        Gmail[Gmail IMAP]
        GoogleAI[Google Gemini API]
        LiteLLM_Proxy[LiteLLM / Custom Endpoint]
    end

    User --> Main
    Main --> AC
    Main --> PH
    Main --> IP
    Main --> Settings

    AC --> DB_Layer
    PH --> DB_Layer

    IP --> Email_Layer
    Email_Layer --> Gmail

    IP --> AI_Layer
    AI_Layer --> GoogleAI
    AI_Layer --> LiteLLM_Proxy

    IP --> DB_Layer

    Settings --> Config

    DB_Layer --> SQLite

    classDef ui fill:#e1f5fe,stroke:#01579b,stroke-width:2px;
    classDef logic fill:#fff9c4,stroke:#fbc02d,stroke-width:2px;
    classDef db fill:#e0f2f1,stroke:#00695c,stroke-width:2px;
    classDef ext fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px;

    class AC,PH,IP,Settings ui;
    class DB_Layer,AI_Layer,Email_Layer logic;
    class SQLite,Config db;
    class Gmail,GoogleAI,LiteLLM_Proxy ext;

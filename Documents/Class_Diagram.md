```mermaid
classDiagram

class Document {
    +str document_id
    +str version_id
    +str title
    +date revision_date
    +str? organization
    +str file_path
    +str sha256
}

class SourceMetadata {
    +Literal["main"|"addendum"|"appendix"] section_type
    +int? chapter
    +str? chapter_title
    +str? article
    +str? article_title
    +date? addendum_date
    +int? appendix_number
    +str? appendix_title
}

class SourceLocation {
    +int start_offset
    +int end_offset
    +int? page
    +check_range()
}

class SourceUnit {
    +str source_id
    +str version_id
    +str text
    +check_length()
}

Document "1" --> "0..*" SourceUnit : contains
SourceUnit *-- SourceMetadata : metadata
SourceUnit *-- SourceLocation : location


```
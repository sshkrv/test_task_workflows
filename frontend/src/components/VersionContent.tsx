interface Props {
  content: Record<string, unknown>;
}

export function VersionContent({ content }: Props) {
  if (content.kind === "image" && typeof content.url === "string") {
    return (
      <figure className="version-content">
        <img src={content.url} alt={String(content.prompt ?? "Generated image")} />
        <figcaption>{String(content.prompt ?? "")}</figcaption>
      </figure>
    );
  }
  if (content.kind === "text") {
    return (
      <div className="version-content">
        <h4>{String(content.headline ?? "")}</h4>
        <p>{String(content.body ?? "")}</p>
      </div>
    );
  }
  return <pre className="version-content">{JSON.stringify(content, null, 2)}</pre>;
}

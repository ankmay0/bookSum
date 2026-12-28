import type { Diagram } from '../../api/types';

export function ConceptDiagram({ diagram }: { diagram: Diagram }) {
  const List = diagram.kind === 'steps' ? 'ol' : 'ul';
  return (
    <section className="card">
      <h2>{diagram.title}</h2>
      <List className={`diagram ${diagram.kind}`}>
        {diagram.items.map((item) => (
          <li key={item.label}>
            <b>{item.label}</b>
            <small>{item.detail}</small>
          </li>
        ))}
      </List>
      <p className="muted">Concept diagram generated from the chapter</p>
    </section>
  );
}

import { QueryParamsEditor } from './QueryParamsEditor';

export function HeadersEditor({ headers, onChange }) {
  return (
    <QueryParamsEditor
      items={headers}
      onChange={onChange}
      keyPlaceholder="Header-Name"
      valuePlaceholder="Header value or {{variable}}"
      addLabel="Add Header"
    />
  );
}

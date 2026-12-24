import { Search } from 'lucide-react';
import { useId, type InputHTMLAttributes } from 'react';

interface SearchInputProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: string;
}

export function SearchInput({
  className = '',
  id,
  label,
  ...props
}: SearchInputProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;

  return (
    <div className="field">
      <label className="field__label" htmlFor={inputId}>
        {label}
      </label>
      <div className="search-input">
        <Search aria-hidden="true" className="search-input__icon" size={18} />
        <input
          className={`input ${className}`.trim()}
          id={inputId}
          type="search"
          {...props}
        />
      </div>
    </div>
  );
}

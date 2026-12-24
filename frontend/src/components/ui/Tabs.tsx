import {
  useId,
  useRef,
  type KeyboardEvent,
  type ReactNode,
} from 'react';

export interface TabItem {
  value: string;
  label: ReactNode;
  content: ReactNode;
  disabled?: boolean;
}

interface TabsProps {
  items: readonly TabItem[];
  value: string;
  onValueChange: (value: string) => void;
  label: string;
  orientation?: 'horizontal' | 'vertical';
}

export function Tabs({
  items,
  label,
  onValueChange,
  orientation = 'horizontal',
  value,
}: TabsProps) {
  const id = useId();
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const selectedIndex = items.findIndex(
    (item) => item.value === value && !item.disabled,
  );
  const activeIndex =
    selectedIndex >= 0 ? selectedIndex : items.findIndex((item) => !item.disabled);
  const activeItem = items[activeIndex];

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const previousKey = orientation === 'horizontal' ? 'ArrowLeft' : 'ArrowUp';
    const nextKey = orientation === 'horizontal' ? 'ArrowRight' : 'ArrowDown';
    let nextIndex: number | undefined;

    if (event.key === 'Home') {
      nextIndex = items.findIndex((item) => !item.disabled);
    } else if (event.key === 'End') {
      for (let index = items.length - 1; index >= 0; index -= 1) {
        if (!items[index]?.disabled) {
          nextIndex = index;
          break;
        }
      }
    } else if (event.key === previousKey || event.key === nextKey) {
      const direction = event.key === nextKey ? 1 : -1;

      for (let offset = 1; offset <= items.length; offset += 1) {
        const index =
          (activeIndex + direction * offset + items.length) % items.length;

        if (!items[index]?.disabled) {
          nextIndex = index;
          break;
        }
      }
    } else {
      return;
    }

    event.preventDefault();

    if (nextIndex !== undefined && nextIndex >= 0) {
      const nextItem = items[nextIndex];

      if (nextItem) {
        onValueChange(nextItem.value);
        refs.current[nextIndex]?.focus();
      }
    }
  }

  if (!activeItem) {
    return null;
  }

  return (
    <div className="tabs">
      <div
        aria-label={label}
        aria-orientation={orientation}
        className="tabs__list"
        role="tablist"
      >
        {items.map((item, index) => {
          const selected = index === activeIndex;
          const tabId = `${id}-tab-${index}`;

          return (
            <button
              aria-controls={`${id}-panel`}
              aria-selected={selected}
              className="tabs__tab"
              disabled={item.disabled}
              id={tabId}
              key={item.value}
              onClick={() => onValueChange(item.value)}
              onKeyDown={handleKeyDown}
              ref={(element) => {
                refs.current[index] = element;
              }}
              role="tab"
              tabIndex={selected ? 0 : -1}
              type="button"
            >
              {item.label}
            </button>
          );
        })}
      </div>
      <div
        aria-labelledby={`${id}-tab-${activeIndex}`}
        className="tabs__panel"
        id={`${id}-panel`}
        role="tabpanel"
        tabIndex={0}
      >
        {activeItem.content}
      </div>
    </div>
  );
}

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { saveProgress } from '../../api/endpoints';
import { bookQuery, cardQuery, libraryQuery } from '../../api/queries';
import type { Progress } from '../../api/types';

/** Save "done" and the ticked actions. The screen changes at once, the server follows. */
export function useSaveProgress(bookId: string, number: string) {
  const queryClient = useQueryClient();
  const { queryKey } = cardQuery(bookId, number);
  return useMutation({
    scope: { id: `progress-${bookId}-${number}` }, // quick clicks are saved one after the other
    mutationFn: (progress: Progress) => saveProgress(bookId, number, progress),
    onMutate: async (progress) => {
      await queryClient.cancelQueries({ queryKey });
      queryClient.setQueryData(queryKey, (card) => card && { ...card, ...progress });
    },
    onError: () => queryClient.invalidateQueries({ queryKey }), // show what is really saved
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: bookQuery(bookId).queryKey, exact: true });
      void queryClient.invalidateQueries({ queryKey: libraryQuery.queryKey });
    },
  });
}

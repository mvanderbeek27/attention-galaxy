const params = new URLSearchParams(location.search)

export const SCENERY_ON = params.get('bg') !== '0' && params.get('scenery') !== '0'
